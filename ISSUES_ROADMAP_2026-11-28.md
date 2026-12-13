# cortlandCrimeScraper Issue Roadmap (2026-11-28)

## Current status snapshot

- Core pipeline is operational for stored/imported articles and parse-only refresh.
- Main blockers are external access constraints (Voice Cloudflare challenge, Standard migration/history gaps).
- Flask verification UI works in read-only/admin-token mode and now supports source-specific rescrape actions.
- Test suite includes offline safety defaults and integration-test opt-in.

## Prioritized issue backlog

### P0 - External/data coverage

- [x] CCR-009: Onboard Cortland County Sheriff press releases as a first-class source
  - **Why:** `https://www.cortlandcountysheriffny.gov/newspressreleases` can expand coverage without the current Voice access blocker
  - **Completed:** source-specific discovery/fetch module, refresh-runner routing, sheriff attribution column, runbook commands, and preview/import tests are in place

- [ ] CCR-001: Resolve Cortland Voice discovery access with publisher-approved channel
  - **Why:** automated discovery remains blocked (HTTP 403 challenge pages)
  - **Acceptance:** approved feed/API/export workflow documented and production runbook updated

- [x] CCR-002: Complete Standard historical coverage reconciliation
  - **Why:** partial run left discovered URLs unimported and parsing failures
  - **Completed:** added `police_fire/cortland_standard/reconcile_manifest.py` and tests to produce manifest-vs-database gap reports

### P1 - Reliability and maintainability

- [x] CCR-003: Add robust run-resume/retry diagnostics for long browser exports
  - **Why:** runs can stop on transient browser/network errors (`ERR_NETWORK_IO_SUSPENDED`)
  - **Completed:** manifest now persists run-state diagnostics (`phase`, `last_url`, `error_type`, `error_message`, `updated_at`) including failure context

- [x] CCR-004: Fix verify-page rescrape controls to use POST and support Standard
  - **Why:** template had a TODO and GET link pointing to POST-only endpoint
  - **Completed:** added source-specific POST forms and Standard rescrape route

- [x] CCR-005: Expand Flask endpoint tests for mutation safety and source controls
  - **Why:** prevent regressions in route methods and authorization paths
  - **Completed:** tests now cover read-only blocking, GET 405 on both rescrape routes, and source-specific verify-page controls

### P2 - Data quality and DX

- [x] CCR-006: Strengthen unstructured Standard tests with field-level assertions
  - **Why:** one integration test still verifies only count
  - **Completed:** multi-person integration test now verifies source attribution and non-empty extracted fields

- [x] CCR-007: Refresh stale architecture notes in AGENTS documentation
  - **Why:** doc sections still referenced missing `base.py`
  - **Completed:** corrected base/import troubleshooting and logging state text

- [x] CCR-008: Define milestone plan for location normalization table split
  - **Why:** `Incident.incident_location` TODO remains unresolved
  - **Completed:** drafted `LOCATION_TABLE_SPLIT_RFC.md` with phased migration and validation criteria

## Work log (this session)

- Added shared rescrape helper and a new Standard rescrape POST route in `flask_app/app.py`.
- Updated verify page controls in `flask_app/templates/verify_article.html` to submit POST forms for both sources.
- Extended Flask tests in `tests/test_flask_app.py` for Standard rescrape route/method and source-specific verify-page controls.
- Updated stale notes in `AGENTS.md` around `base.py` and logging state.
- Added browser-export manifest run-state diagnostics for failure triage in `police_fire/cortland_standard/browser_export.py` and tests in `tests/test_standard_browser_export.py`.
- Replaced TODO-only assertion in `police_fire/cortland_standard/tests/test_scrape_unstructured_police_fire_details.py` with concrete field checks.
- Added a phased location-table migration proposal in `LOCATION_TABLE_SPLIT_RFC.md`.
- Improved location normalization reliability in `police_fire/data_normalization/normalize_incident_locations.py` with expanded tests.
- Added Standard manifest reconciliation tooling in `police_fire/cortland_standard/reconcile_manifest.py` with tests in `tests/test_manifest_reconciliation.py`.
- Added focused location backlog tracking in `LOCATION_ISSUES_2026-11-28.md`.
- Added phase-1 Cortland County Sheriff source onboarding (`police_fire/cortland_county_sheriff/scrape_articles.py`) with refresh routing, schema attribution column, and tests.
- Added dedicated Sheriff source follow-up backlog in `SHERIFF_SOURCE_ISSUES_2026-11-28.md`.
- Added location normalization table + FK model/migration and idempotent backfill utility/tests.
- Added bounded Sheriff source runbook commands in `README.md`.
- Added dual-write location linkage in refresh/structured parsing plus geocoding resilience hardening with tests.
- Expanded Sheriff parser coverage with retry/backoff and selector-fallback tests.
- Added Sheriff archive pagination support (`?page=`) and date extraction fallbacks (headline/object-id) with expanded tests.
- Added optional strict `--auto-verify` mode in refresh parsing for source-linked incidents with matching-name checks.
- Filed follow-up hardening issues: #134 (backup validation), #135 (schema preflight), #136 (real-page sheriff fixtures), #137 (structured Flask mutation logging).
- Added real sheriff page fixtures (`tests/fixtures/sheriff/`) and fixture-backed pagination/date parsing tests to start #136.
- Added `police_fire/data_normalization/standardize_charge_catalog.py` for canonical charge naming, category assignment, and duplicate collapse with test coverage.

## Next issues to work down

1. #137 - replace Flask mutation-path `print()` statements with structured logging.
2. Charge catalog follow-through - run bounded `standardize_charge_catalog` previews/apply in development then production.
3. Sheriff ingest follow-through - run bounded 2025 import/parse passes after schema/migration validation.

