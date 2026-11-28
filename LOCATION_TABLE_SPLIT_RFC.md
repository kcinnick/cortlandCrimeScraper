# Incident Location Normalization RFC

Date: 2026-11-28
Status: Draft
Owner: cortlandCrimeScraper maintainers

## Problem

`Incident` currently stores raw location text and optional lat/lng directly on each row (`models/incident.py`).
This causes duplicate location strings, inconsistent naming, and no clear place for canonical geocoding metadata.

## Goals

- Normalize repeated locations into a dedicated table.
- Preserve current scraper behavior during migration (no ingestion downtime).
- Keep existing queries working through a compatibility window.
- Support future location QA/geocoding refresh workflows.

## Non-goals

- Full geospatial indexing or map features in this phase.
- Aggressive automatic location deduplication by fuzzy matching.

## Proposed schema

### New table: `incident_location`

- `id` (PK)
- `location_text` (required, canonical display text)
- `location_text_normalized` (required, lowercased/collapsed form for matching)
- `latitude` (nullable string for compatibility with existing storage type)
- `longitude` (nullable string for compatibility with existing storage type)
- `created_at` (timestamp)
- `updated_at` (timestamp)

### Incident changes

- Add `incident_location_id` (nullable FK to `incident_location.id`)
- Keep existing columns temporarily:
  - `incident_location`
  - `incident_location_lat`
  - `incident_location_lng`

## Migration plan (phased)

### Phase 1: Additive migration

1. Add `incident_location` table.
2. Add `incident.incident_location_id` nullable FK + index.
3. Backfill existing incidents:
   - Group by `(incident_location, incident_location_lat, incident_location_lng)`
   - Create one location row per distinct tuple
   - Set `incident_location_id` on matching incidents
4. Leave legacy location columns untouched.

### Phase 2: Dual-write compatibility

1. Update ingestion/parsing paths to set `incident_location_id`.
2. Continue writing legacy columns from canonical location row for backward compatibility.
3. Update Flask/UI reads to prefer normalized table when available.

### Phase 3: Read switch + cleanup

1. Remove legacy-column reads from application paths.
2. Validate parity via spot checks and counts.
3. Drop legacy columns in a later migration once stable.

## Backfill safety and validation

- Run in development first with row-count and null-rate checks.
- Validation checks:
  - Incident count unchanged.
  - `incident_location_id` populated for all rows where legacy `incident_location` was non-null.
  - No orphaned `incident_location_id` values.
- Keep migration idempotent by matching on normalized tuple keys.

## Compatibility notes

- Keep latitude/longitude as strings initially to avoid broad type churn.
- Optional follow-up can migrate to numeric types after normalization stabilizes.

## Open questions

- Should `location_text_normalized` enforce uniqueness globally or only with lat/lng?
- Do we want source-specific variants (e.g., "Cortlandville" vs "Town of Cortlandville") mapped via aliases?
- Should unresolved/unknown location values map to a sentinel row or remain null?

## Acceptance criteria for CCR-008

- Migration proposal documented (this RFC).
- Clear phased rollout with compatibility window.
- Backfill validation criteria defined before implementation.

