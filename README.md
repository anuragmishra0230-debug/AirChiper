# AeroCipher AI

Investigate the Past. Predict the Future. Engineer a Cleaner Tomorrow.

AeroCipher is a local environmental intelligence application with a React investigation console, a FastAPI scientific service, and an evidence store. The live briefing requests browser location permission and uses a named reference city when location is unavailable. Open-Meteo provides the keyless first-run experience. Tutorial Mode in the top corner opens nine editable, isolated demonstrations.

## Run on Windows

Install Python 3.12 or newer and Node.js 22.12 or newer. From the repository root run the launcher.

```powershell
.\scripts\start-local.ps1
```

Open [the local application](http://127.0.0.1:5173/) and [the interactive API documentation](http://127.0.0.1:8000/docs). The launcher installs dependencies on first use and writes service logs under the ignored `.run` directory. On this workstation, the project-local PostgreSQL 16 cluster listens on 127.0.0.1 port 55432. Its connection string and generated role credentials are in the ignored `.env` file.

### Manual native startup

From a clean checkout, native development defaults to SQLite and supports a PostgreSQL connection through `DATABASE_URL`. Copy `.env.example` to `.env` to customize a new checkout. Preserve an existing environment file.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

In another terminal run the frontend.

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev
```

On macOS or Linux, use `python3 -m venv .venv`, `.venv/bin/python` and `npm` for the equivalent commands.

### Docker Compose

Create `.env` from the example on a new installation. Supply a random URL-safe `POSTGRES_PASSWORD` and distinct organizer and reviewer tokens of at least 32 characters. Compose builds the frontend, serves it with Nginx, proxies the API on the same origin and migrates a PostgreSQL 16 volume.

```sh
docker compose up --build -d
docker compose logs backend
```

Use port 5173. Stop any native listener on that port first, or change the host port mapping. `docker compose down` stops the services while retaining the database volume. Run one API worker per deployment because this version coordinates caches, jobs and tutorial sessions in one process. For a networked installation, terminate HTTPS at a reverse proxy and configure the allowed origins. Set the Open-Meteo plan and attribution appropriate to your use.

## Configuration

| Setting | Purpose |
| --- | --- |
| DATABASE_URL | Native SQLAlchemy SQLite or postgresql+psycopg connection string |
| POSTGRES_PASSWORD | Password for the Compose database |
| OPENAQ_API_KEY | Station metadata, latest results and recent hourly aggregates from OpenAQ v3 |
| CPCB_API_KEY | Indian OGD monitoring feed |
| FIRMS_MAP_KEY | NASA FIRMS VIIRS thermal-detection feed |
| HYSPLIT_JOB_DIR | Optional operator-controlled directory of normalized, authorized trajectory job exports |
| ORGANIZER_TOKEN and REVIEWER_TOKEN | Distinct server-validated credentials for publishing missions and reviewing operational evidence |
| CORS_ORIGINS | Comma-separated trusted frontend origins |

Volunteer registration issues a random bearer credential. The database stores its digest. Joining a mission is idempotent for that credential. In the Community Actions view, use the organizer credential to create a live mission and submit a document reference. Use the independent reviewer credential to record a review. Separate people should control those credentials for an actual community deployment. The browser holds privileged credentials only in component memory. The project awards no points for joining.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
npm.cmd --prefix frontend run build
$env:PLAYWRIGHT_CHANNEL='msedge'
npm.cmd --prefix frontend run e2e
```

Start both native services before the browser suite. For a default Playwright Chromium installation, run `npx playwright install chromium` inside `frontend` and omit the channel override. Tests use temporary evidence databases for backend writes and isolated tutorial sessions for browser missions.

## Demonstration and implementation

- [Three-minute judge walkthrough](docs/DEMO.md)
- [Architecture, algorithms, provenance and limitations](docs/SCIENCE.md)
- [Acceptance and verification checklist](docs/VERIFICATION.md)

The offline tutorial requires the running local application and installed dependencies. The repository bundles the weather inputs, nine presets, geographic vectors, fonts and analysis code. Live data collection requires internet access. Every synthetic screen carries the simulation banner. Archived replay also displays the collection date and retains each original observation and forecast validity time.

