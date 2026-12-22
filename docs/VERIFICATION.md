# Acceptance and verification

The local deployment was exercised on 26 November 2026 using the Windows host, Python 3.13, Node.js 24, PostgreSQL 16, and headless Microsoft Edge. Native startup and the frontend production build were exercised. The Docker Compose deployment is supplied for environments with a container engine.

| Capability | Verification and boundary |
| --- | --- |
| Live briefing | Actual CAMS Global and NOAA GFS responses arrived through the backend. An inspected Delhi query returned 408 hourly valid times per feed. The PM2.5 card identified a regional model estimate. |
| Location and LiveSync | Browser tests cover permissioned, rounded coordinates, reference-city selection, mobile navigation and a second automatic request at the selected 20-second interval. Default is 30 seconds. |
| Database | Alembic migrations applied to the project-local PostgreSQL cluster. A live check found persisted future forecasts, ingestion runs, weather rows and analysis records. |
| Truth Inspector | Tests cover compatible units and windows, unknown metadata, stale data, conflicting measurements, co-located copies, independent medians, flatline handling in the engine and source removal. |
| Rewind | The synthetic anomaly uses 14 earlier comparison hours. Tests verify displacement and direction under known winds, a time-inconsistent fire and a spatially inconsistent fire. |
| Shadow and maps | Browser checks verify that wind edits change the actual rendered line. Numeric tests verify distance, missing winds and calm conditions. Geographic screening found six catalogued places along the live Delhi example path. |
| Parallel Universe | Known historical matches, missing history, comparable station-hour differences, daily coverage and historical controls are exercised. |
| Cure Lab | CP-SAT enforces budget and effort limits. A browser test changes the budget and observes the resulting empty feasible plan. The planning workflow stores assumptions separately from operational outcomes. |
| Community actions | Tests cover mission creation, idempotent joining, role checks, separate reviewer approval and offline simulated review. Separate credentials require separate human control for real-world independent verification. |
| Accuracy | Tests pair saved forecasts with eligible later station hours, prevent duplicates, reject late-issued forecasts, validate MAE/RMSE and check chronological calibration. Live performance remains unknown until enough independent station hours accumulate. |
| Tutorial and archive | All nine bundled presets run against the common scientific engine. Backend tests forbid network collection in tutorial sessions and check that live tables stay empty. A real stored live collection was replayed with its original UTC date. |
| API credentials | Missing-key handling and representative successful response contracts were tested for OpenAQ, CPCB and FIRMS. Credentialed upstream availability and current coverage were unverified on this machine. |
| HYSPLIT | The authorized job exchange accepts validated, provenance-bearing manifests. A synthetic contract test checks import and fallback. No external NOAA job was submitted or validated in this installation. |
| Geography | Offline vectors include 177 country features, 7,342 populated places, 103 regional river features and selected regional roads, with source archive hashes. Online street tiles are optional. |
| Packaging | Frontend type checking and production compilation passed. A container runtime was unavailable on this host. Dockerfiles and Compose configuration are included. |

## Test entry points

- `backend/tests/test_science.py` covers deterministic algorithms and all nine offline scenarios.
- `backend/tests/test_api.py` covers the API, missing credentials, request limits, persistence boundaries, cache coordination and community authorization.
- `backend/tests/test_accuracy.py` verifies forecast vintage, evaluation chronology, replay and calibration.
- `backend/tests/test_providers.py` exercises provider response parsing and rate-limit behavior with explicit test fixtures.
- `backend/tests/test_extended.py` and `test_aqi_bands.py` cover daily coverage, spatial matching, independently supplied trajectories and AQI band boundaries.
- `frontend/tests` exercises the rendered browser application against the running local API.

The backend suite reports a Starlette test-client deprecation warning about its HTTPX compatibility layer. The warning does not affect the test assertions. The in-app browser bridge was unavailable, so rendered-page verification used the local Edge browser suite and its captured briefing.

