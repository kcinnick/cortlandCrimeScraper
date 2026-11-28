# Location Mapping Issues (2026-11-28)

## Priority backlog

- [x] LOC-001 (P0): Implement normalized `incident_location` table + FK on `incident`
  - Scope: additive migration only, no destructive drops
  - Completed: added `models/incident_location.py`, `incident.incident_location_id`, and migration `b7e2c4d1f8aa_add_incident_location_table.py`

- [x] LOC-002 (P0): Build idempotent location backfill utility
  - Scope: group by `(incident_location, incident_location_lat, incident_location_lng)` and assign FK
  - Completed: added `police_fire/data_normalization/backfill_incident_locations.py` with idempotency tests in `police_fire/data_normalization/tests/test_backfill_incident_locations.py`

- [ ] LOC-003 (P1): Add dual-write in ingestion paths
  - Scope: structured scraper + refresh parser populate both legacy columns and normalized reference
  - Acceptance: new incidents preserve current behavior while setting normalized location linkage

- [ ] LOC-004 (P1): Harden geocoding/network error handling
  - Scope: request timeout/retry policy, explicit non-200 handling, optional dry-run mode
  - Acceptance: failures are captured as structured records with retryable classification

- [x] LOC-005 (P1): Improve location normalization rules and tests
  - Completed in this session
  - Files: `police_fire/data_normalization/normalize_incident_locations.py`, `police_fire/data_normalization/tests/test_normalize_incident_locations.py`

## Notes

- This issue list complements the broader migration proposal in `LOCATION_TABLE_SPLIT_RFC.md`.
- Keep legacy location columns until dual-write/read compatibility window has completed.

