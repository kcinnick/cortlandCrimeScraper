# Cortland County Sheriff Source Issues (2026-11-28)

## Priority backlog

- [x] SHR-001 (P0): Add Sheriff source routing to refresh pipeline
  - Completed: `--source sheriff` now routes discovery/fetch and source attribution in `police_fire/refresh_data.py`

- [x] SHR-002 (P0): Add Sheriff source attribution column on incidents
  - Completed: `cortlandCountySheriffSource` added to `models/incident.py` and Alembic migration `9a1d2f4b6c7e_add_sheriff_source_column.py`

- [x] SHR-003 (P0): Implement initial Sheriff discovery/article parser module
  - Completed: `police_fire/cortland_county_sheriff/scrape_articles.py` (URL validation, listing discovery, article fetch/parse)

- [x] SHR-004 (P0): Validate selectors against live page variants and archive pagination behavior
  - Acceptance: at least two real-page fixtures (listing + article variant) and robust fallback selectors
  - Completed: added saved live fixtures in `tests/fixtures/sheriff/` (page 1, page 191, and historical article variant) with fixture-backed tests in `tests/test_sheriff_scrape.py`

- [x] SHR-005 (P1): Add source-specific refresh runbook steps (audit/preview/apply/parse)
  - Completed: README includes bounded Sheriff audit/preview/apply/parse commands and pilot caveats

- [x] SHR-006 (P1): Add resilience controls (request retries, backoff, and structured fetch errors)
  - Completed: bounded retries/backoff for transient HTTP and request exceptions with tests in `tests/test_sheriff_scrape.py`

## Notes

- Keep this source in preview/controlled runs until selector stability is validated.
- Continue to treat extraction as unverified allegations pending manual review.

