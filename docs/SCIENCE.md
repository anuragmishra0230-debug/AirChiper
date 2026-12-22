# Architecture and scientific methods

## Data flow

```mermaid
flowchart LR
  Providers[Environmental providers] --> Cache[Async collectors and shared cache]
  Cache --> Live[Validated live dataset]
  Live --> Store[(PostgreSQL evidence store)]
  Live --> Core[Scientific analysis functions]
  Store --> Replay[Read-only archived inputs]
  Replay --> Session[Private tutorial session]
  Fixtures[Bundled synthetic inputs] --> Session
  Session --> Core
  Core --> API[Typed FastAPI reports]
  API --> UI[React investigation console]
  Store --> Evaluation[Forecast evaluation]
  Evaluation --> API
```

The browser sends coordinates rounded to 0.1° for device locations. The server rounds every live region, including manual requests, before collection and persistence. More precise positions in evidence records belong to published monitoring stations, model grid centers or satellite detections. Synthetic coordinates remain in the tutorial namespace. The reference city is explicitly identified when permission is denied.

The UI checks the local API every 30 seconds by default. Controls allow 20 or 25 seconds. Hidden tabs suspend polling. Concurrent requests share collection tasks by provider and coarse region. The scheduler revisits recently active regions. Failed requests have bounded retry and timeout behavior, a failure cooldown and an explicit health record. A retained successful payload preserves its original retrieval timestamp. One API process owns coordination in this deployment.

## Provider contracts

| Source | Inputs and interpretation | Normal collection interval |
| --- | --- | --- |
| Open-Meteo air quality | Explicit CAMS Global domain, six mass-concentration fields, source units, returned grid coordinates, hourly validity in UTC. Nominal grid spacing is 0.4°. Hourly output can interpolate the model's native data. | 3 hours |
| Open-Meteo weather | NOAA GFS Global winds at 10 m in m/s, temperature and relative humidity at 2 m, rainfall, past and forecast valid times. The past-day series contains historical model output. | 1 hour |
| OpenAQ v3 | Up to three fixed stations from the nearby location search. Latest results preserve sensor metadata. Hourly aggregates are preferred for comparison and require reported coverage of at least 75%. Recent PM2.5 history covers up to 14 days per sensor. | 30 minutes |
| CPCB via data.gov.in | Server-side key, paginated city filter and 25 km local check in six configured Indian city regions. The adapter reads reported mass units and feed update time. Missing observation time, averaging window or unit prevents fusion. | 1 hour |
| NASA FIRMS | VIIRS S-NPP near-real-time CSV for a three-day window and bounded region. Each valid detection carries acquisition time, sensor, coordinates and source confidence. | 1 hour |
| HYSPLIT | Operator-supplied results matched on origin, direction and start time. Each normalized artifact identifies its model version, meteorology, job state and provenance. | Read from configured exchange directory |

Standard Open-Meteo hourly responses do not supply a run initialization timestamp. The application preserves an unknown value. Forecast evaluation uses the time AeroCipher actually acquired a prediction as its earliest provable availability. A fresh HTTP response cannot advance a measurement's observation time.

[Open-Meteo air quality](https://open-meteo.com/en/docs/air-quality-api) · [Open-Meteo weather](https://open-meteo.com/en/docs) · [OpenAQ v3](https://docs.openaq.org/api) · [CPCB catalogue](https://data.gov.in/resource/real-time-air-quality-index-various-locations) · [FIRMS area service](https://firms.modaps.eosdis.nasa.gov/api/) · [NOAA HYSPLIT](https://www.arl.noaa.gov/hysplit/)

## Truth Inspector and Indian AQI

Ground PM2.5 fusion requires a known one-hour interval, recognized mass unit, nonnegative concentration, an observation within three hours, and distance within 25 km. The comparison uses a common ending timestamp. Six identical recent values trigger a flatline flag. A jump above 50 µg/m³ receives a review note and can still support a genuine anomaly.

Canonical site names and coordinates identify copies. Co-location within 100 m conservatively groups records even with different site labels. Contradictory values within such a group exclude the group. The regional station estimate is the median of accepted independent sites. Its displayed range is the observed spread. The disagreement flag uses a spread exceeding both 10 µg/m³ and 20% of the median. These are screening heuristics. Sparse evidence, ambiguous identities and complex terrain limit representativeness. A what-if source exclusion reruns the calculation.

Indian AQI is computed separately per station. Eligible 24-hour pollutant means need at least 16 distinct valid hourly samples. CO and ozone use complete eight-hour windows, with the one-hour ozone exception in its high bands. CO is converted to mg/m³. The maximum eligible sub-index requires at least three pollutants, including PM2.5 or PM10. An eligible severe open-ended band produces the category and withholds an unsupported exact numerical value. National indices are never averaged. [CPCB National AQI report and breakpoint table](https://cpcb.nic.in/displaypdf.php?id=bmF0aW9uYWwtYWlyLXF1YWxpdHktaW5kZXgvRklOQUwtUkVQT1JUX0FRSV8ucGRm)

## Rewind and Shadow

An event needs a qualified ground hour more than the larger of 10 µg/m³ or three scaled median absolute deviations above its historical median. The baseline uses earlier measurements from the same site, pollutant, averaging period and UTC hour. At least seven historical values are required.

The fallback transport model integrates one-hour spherical steps using the wind at the analysis grid cell. Meteorological direction indicates where wind comes from. Backward steps use the preceding wind interval. A missing interval truncates the result. Alternative directions of ±15° illustrate sensitivity. They have no probabilistic interpretation. These paths omit vertical mixing, spatially varying winds, deposition, chemistry, terrain and emissions inventories.

Rewind compares acquisition time with the investigated interval, then screens distance to the nearest hourly position using a 25 km threshold. A consistent thermal signal supports an investigation. It cannot establish fire type or attribution. Shadow screens catalogued settlements within 25 km of the center path using local planar segment distances. Natural Earth has selective settlement coverage. The map and corridor provide geographic context, without local exposure or dose estimates. [Natural Earth data terms](https://www.naturalearthdata.com/about/terms-of-use/)

### Authorized HYSPLIT exchange

Set `HYSPLIT_JOB_DIR` to a readable administrator-controlled directory. An authorized external runner writes a normalized JSON manifest named after its job ID. Write it atomically after the runner receives a status update. The API exposes the typed manifest at `/openapi.json` under `Job` and lists jobs at `/api/trajectory/jobs`. Each manifest includes an ID, pending/running/failed/restricted/completed state, direction, UTC start point, compute time, model version, meteorology and a provenance reference. Completed exports must have ordered hourly endpoint coordinates, beginning at the declared origin. The optional height is in meters.

A matching completed trajectory must start within 2 km and in the analysis hour. Explicit wind adjustments invoke the sensitivity model. The installation includes no NOAA account, meteorological archive or HYSPLIT executable. External job submission belongs to the authorized runner. Local import verifies the exchange structure and provenance fields. Scientific validation of an external model run remains with its operator.

## Parallel Universe and Cure Lab

Historical matching offers same-hour samples or daily means with at least 18 complete meteorological and PM2.5 samples. Earlier days supply the scaling data. The algorithm uses wind vector components, temperature, humidity, rain and cyclical season. Interquartile scaling with fixed floors prevents near-constant weather from dominating. The UI exposes wind weighting, sample size and alternative cleaner model matches. Matched-station differences use common sites. Missing fire coverage produces an unknown value. Meteorological similarity alone cannot identify an emissions cause.

Cure Lab uses CP-SAT to choose at most one of four incremental levels per enabled action. The objective is total potential PM2.5 mass avoided. Both cost and effort constrain selection. Input activity multiplied by a configurable factor and implementation fraction gives mass. Lower and upper values apply the chosen fractional factor uncertainty. Additivity assumes distinct activities and linear costs. Default numbers are demonstration assumptions. Local cost records, engineering factors and activity baselines are needed before operational use.

## Accuracy, community records and provenance

A forecast must have been retrieved before the corresponding station hour began. The evaluator approximates the hourly model mean using adjacent endpoints from the same forecast vintage and compares with the local station median. Uniqueness constraints prevent repeat counting. After 30 matched hours, the service reports MAE and RMSE by region and pollutant. It trains a bias adjustment on the oldest 80% and evaluates it on the newest 20%. The adjusted regional estimate is shown separately when held-out MAE improves. A small or spatially biased sample limits generalization.

Evidence-derived missions identify their trigger, objective and responsible institution. Organizers publish eligible missions and submit operational records. Independent reviewers attest that they inspected the reference. The system enforces role separation and records the decision. It does not authenticate the contents of external documents automatically. Participation is a count of registered credentials. A community environmental trend can have multiple causes and is never credited to a volunteer.

The database stores providers, station identities, measurements, weather hours, forecasts, ingestion runs, thermal detections, immutable replay snapshots, typed analysis results, evaluation pairs, calibration versions, community accounts, missions, participation, outcomes and audit events. Scientific outputs with heterogeneous structures share the indexed identity and typed JSON payload of the analysis-results table. Live raw inputs and tutorial sessions use separate storage paths. Tutorial sessions expire after two hours of inactivity or on explicit exit.

## Repository map

| Location | Contents |
| --- | --- |
| backend/app/providers.py | Provider adapters, retry rules and coordinated cache |
| backend/app/science.py, aqi.py, settlements.py | Verification, anomaly detection, transport, historical matching, optimization, indices and geographic screening |
| backend/app/db.py, archive.py | SQLAlchemy persistence, historical replay and evaluation |
| backend/app/community.py | Credential handling, mission participation and review |
| backend/app/tutorial.py and backend/fixtures | Scenario definitions and reproducible meteorological inputs |
| frontend/src | React Router views, TanStack Query polling, accessible controls, charts and Leaflet maps |
| frontend/public/geography | Bundled reference geography and source archive hashes |
| migrations and docker-compose.yml | Alembic schema and local PostgreSQL deployment |

