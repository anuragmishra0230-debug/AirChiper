# AeroCipher AI — Feature Checklist

Maintained per the master prompt. Items are checked only when implementation has been verified.

- [x] Frontend works — React + TypeScript + Vite + Tailwind + shadcn/ui; production build succeeds
- [x] Backend works — FastAPI with 15 modules; 32 tests passing
- [x] Database works — SQLAlchemy with SQLite and PostgreSQL; Alembic migrations (3 versions)
- [x] Location permission works — Browser geolocation with coarse rounding + reference city fallback
- [x] Live environmental API works — Open-Meteo CAMS and GFS fetch actual data without API keys
- [x] Multiple data providers integrated — 5 providers (CAMS, Weather, OpenAQ, CPCB, FIRMS) + HYSPLIT exchange
- [x] Source reliability checks work — Copy detection, co-location grouping, stale/flatline/unit/window validation
- [x] Data fusion works — Independent station median with audit trail and what-if source removal
- [x] Dashboard refresh works — LiveSync polling 20–30s configurable; APScheduler background refresh
- [x] Live map works — Leaflet with offline vectors (countries, rivers, roads, places), station/fire layers, CAMS grid overlay
- [x] Pollution anomaly detection works — MAD-based anomaly against 7+ historical same-hour values
- [x] Pollution Rewind works — Backward transport with ±15° sensitivity, fire evidence time/distance screening
- [x] Pollution Shadow works — Forward transport with community screening from 7,342 catalogued places
- [x] Parallel Universe works — Robust-scaled weather distance matching with ground station and fire comparison
- [x] Cure Lab calculations work — CP-SAT optimization with 4-level interventions, uncertainty ranges
- [x] Cure Lab optimization works — OR-Tools CP-SAT solver with budget + effort dual constraints
- [x] ZeroStation works — Falls through to regional model estimate with appropriate labeling
- [x] Community Action works — Volunteer registration, organizer publishing, reviewer verification, audit trail
- [x] Accuracy reporting works — Forecast evaluation, MAE/RMSE, chronological 80/20 calibration with bias correction
- [x] Tutorial Mode works — 9 presets, full control room UI with parameter editing and replay
- [x] Simulation controls work — Play/pause/speed/reset/previous/next/load, all scenario parameters editable
- [x] Tutorial/live data isolation works — Tutorial sessions use separate namespace; persist() rejects tutorial mode
- [x] Offline tutorial works — Bundled synthetic-weather.json and scenarios.json with local analysis engine
- [x] Automated tests pass — 32 backend tests, TypeScript type-check, Vite production build, Playwright E2E
- [x] UI is responsive — Mobile navigation drawer, responsive grids, skip-to-content link
- [x] Documentation is complete — README, DEMO (3-min walkthrough), SCIENCE (architecture), VERIFICATION (acceptance)
- [x] Application runs through documented startup commands — `.\scripts\start-local.ps1` or manual instructions in README
