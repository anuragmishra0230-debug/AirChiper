import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Check,
  Clock3,
  Flame,
  MapPin,
  Pause,
  Play,
  ShieldCheck,
  SlidersHorizontal,
  Wind,
} from "lucide-react";
import { FieldMap } from "./Map";
import { Empty, Sources, Status } from "./Overview";
import { Button } from "./components/ui/button";
import { num, stamp } from "./types";
import type { Report, Controls, Action } from "./types";
type Props = {
  r: Report;
  c: Controls;
  update: (patch: Partial<Controls>) => void;
};
export function Range({
  label,
  value,
  min,
  max,
  step = 1,
  onChange,
  unit = "",
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  onChange: (v: number) => void;
  unit?: string;
}) {
  return (
    <label className="range">
      <span>
        {label}
        <b>
          {num(value, 3)} {unit}
        </b>
      </span>
      <input
        aria-label={label}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(+e.target.value)}
      />
    </label>
  );
}
export function Numeric({
  label,
  value,
  onChange,
  min = 0,
  max,
  step = "any",
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  min?: number;
  max?: number;
  step?: string;
}) {
  return (
    <label className="field">
      {label}
      <input
        type="number"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => {
          const n = e.target.valueAsNumber;
          if (Number.isFinite(n) && n >= min && (max === undefined || n <= max))
            onChange(n);
        }}
      />
    </label>
  );
}
export function TruthLab({ r, c, update }: Props) {
  const t = r.truth;
  function toggle(source: string) {
    update({
      excluded: c.excluded.includes(source)
        ? c.excluded.filter((s) => s !== source)
        : [...c.excluded, source],
    });
  }
  const sources = [
    ...new Set([
      ...r.providers
        .filter((p) => !["Weather", "FIRMS", "HYSPLIT"].includes(p.source))
        .map((p) => p.source),
      ...t.audit.map((x) => x.source),
      ...c.excluded,
    ]),
  ];
  return (
    <>
      <section className="panel">
        <div className="eyebrow">
          <ShieldCheck size={14} /> PM2.5 VERIFICATION
        </div>
        <h2>{t.kind}</h2>
        <div className="lab-value">
          {num(t.value)} <small>µg/m³</small>
        </div>
        <p>
          {t.count} independent station(s) · Valid {stamp(t.valid_at)} ·
          Regional comparator {num(t.regional)} µg/m³
        </p>
        {t.calibrated_regional != null && (
          <p>
            Bias-adjusted regional estimate · {num(t.calibrated_regional)} µg/m³
            · see held-out calibration data below.
          </p>
        )}
        <div className="check-row">
          {sources.map((s) => (
            <label key={s}>
              <input
                type="checkbox"
                checked={!c.excluded.includes(s)}
                onChange={() => toggle(s)}
              />
              {s}
            </label>
          ))}
        </div>
      </section>
      <section className="panel">
        <h2>Reading audit</h2>
        {!t.audit.length ? (
          <Empty>
            No eligible station feed returned readings for this selection.
          </Empty>
        ) : (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "Station / provider",
                    "Concentration",
                    "Observation / retrieval (UTC)",
                    "Decision",
                  ].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {t.audit.map((a) => (
                  <tr key={a.source + a.station}>
                    <td>
                      <b>{a.station}</b>
                      <small>
                        {a.source} · {a.operator ?? "Operator unreported"} ·{" "}
                        {a.minutes ?? "Unknown"} min
                      </small>
                    </td>
                    <td>
                      {num(a.value)} {a.unit}
                    </td>
                    <td>
                      {stamp(a.observed_at)}
                      {a.reported_at && (
                        <small>Provider update {stamp(a.reported_at)}</small>
                      )}
                      <small>{stamp(a.retrieved_at)}</small>
                    </td>
                    <td>
                      {a.accepted ? "Accepted" : a.flags.join(" · ")}
                      <small>{a.note}</small>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <dl className="details">
          {Object.entries(t.confidence).map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
      </section>
      <section className="panel">
        <h2>Indian AQI by station</h2>
        {r.aqi.length ? (
          r.aqi.map((a) => (
            <p key={a.station}>
              {a.station} ·{" "}
              <b
                className={
                  "severity severity-" +
                  (a.category ?? "unknown").replace(" ", "-").toLowerCase()
                }
              >
                {a.category ?? "Insufficient evidence"}
              </b>{" "}
              · {a.aqi ?? "—"} · {a.reason}
            </p>
          ))
        ) : (
          <p>
            Requires eligible ground averages for at least three pollutants,
            including particulate matter.
          </p>
        )}
      </section>
      <section className="panel">
        <h2>Forecast accuracy</h2>
        <p>
          {r.accuracy.status} · {r.accuracy.n} eligible pairs
        </p>
        {r.accuracy.mae !== null && (
          <p>
            MAE {num(r.accuracy.mae)} µg/m³ · RMSE {num(r.accuracy.rmse)} µg/m³
          </p>
        )}
        {r.accuracy.calibration && (
          <details>
            <summary>Calibration history for this version</summary>
            <pre>{JSON.stringify(r.accuracy.calibration, null, 2)}</pre>
          </details>
        )}
      </section>
      <section className="panel">
        <h2>Provider provenance</h2>
        <Sources r={r} />
      </section>
    </>
  );
}
export function Trajectory({
  r,
  c,
  update,
  back,
  city,
}: Props & { back: boolean; city: string }) {
  const p = back ? r.rewind : r.shadow,
    available = Math.max(
      0,
      (p.paths[Math.floor(p.paths.length / 2)]?.length ?? 1) - 1,
    );
  const [step, setStep] = useState(c.hours),
    [play, setPlay] = useState(false),
    [selected, choose] = useState(0);
  useEffect(() => {
    setStep(available);
    setPlay(false);
  }, [available, back]);
  useEffect(() => {
    if (!play) return;
    const timer = setInterval(
      () =>
        setStep((s) => {
          if (s >= available) {
            setPlay(false);
            return s;
          }
          return s + 1;
        }),
      500,
    );
    return () => clearInterval(timer);
  }, [play, available]);
  const fire = p.evidence[selected];
  return (
    <>
      <section className="panel">
        <div className="section-head">
          <div>
            <div className="eyebrow">
              <Wind size={14} /> SURFACE-WIND TRANSPORT
            </div>
            <h2>{back ? "Arriving air pathways" : "Downwind pathways"}</h2>
          </div>
          <span className="chem">
            {p.status.includes("HYSPLIT") ? "HYSPLIT" : "10 m winds"}
          </span>
        </div>
        <p>
          {back
            ? r.event
              ? `Anomaly at ${r.event.station} · ${num(r.event.value)} µg/m³ against a ${r.event.n}-day same-hour baseline of ${num(r.event.baseline)} µg/m³ · ${stamp(r.event.at)}`
              : "Rewind needs a validated station anomaly. The tutorial includes an editable event."
            : "Exploratory transport from the selected location. Local concentrations and exposure remain unknown."}
        </p>
        <FieldMap
          r={r}
          place={r.place}
          path={p}
          step={Math.min(step, available)}
          full
          city={city}
        />
        <div className="player">
          <Button
            variant="outline"
            disabled={!available}
            onClick={() => {
              if (step >= available) setStep(0);
              setPlay(!play);
            }}
          >
            {play ? <Pause size={15} /> : <Play size={15} />}{" "}
            {play ? "Pause" : "Animate"}
          </Button>
          <Range
            label="Timeline"
            min={0}
            max={available || 1}
            value={Math.min(step, available)}
            onChange={setStep}
            unit="h"
          />
        </div>
        <p>{p.status}</p>
      </section>
      <section className="panel">
        <div className="eyebrow">
          <SlidersHorizontal size={14} /> ASSUMPTIONS
        </div>
        <h2>Transport settings</h2>
        <div className="form-grid">
          <Range
            label="Analysis duration"
            min={1}
            max={48}
            value={c.hours}
            onChange={(hours) => update({ hours })}
            unit="h"
          />
          <Range
            label="Wind direction adjustment"
            min={-45}
            max={45}
            value={c.direction_delta}
            onChange={(direction_delta) => update({ direction_delta })}
            unit="°"
          />
        </div>
        <p>
          {p.status.includes("HYSPLIT")
            ? "The solid line follows the supplied model endpoints. Changing the wind adjustment explores the simplified model."
            : "Center line uses the selected wind adjustment. Dashed paths show ±15° sensitivity."}
        </p>
      </section>
      {!back && (
        <section className="panel">
          <div className="eyebrow">
            <MapPin size={14} /> GEOGRAPHIC CONTEXT
          </div>
          <h2>Communities near the center path</h2>
          {p.communities?.length ? (
            <>
              <p>
                Catalogued places within 25 km of the computed line. The hour
                denotes closest approach in this scenario.
              </p>
              {p.communities.map((x) => (
                <div className="line" key={x.name + x.lat}>
                  <b>
                    {x.name} · {x.country}
                  </b>
                  <span>
                    {num(x.km)} km · hour {num(x.hour)}
                  </span>
                </div>
              ))}
              <p>
                Check the latest reference-station observations and local agency
                advisories before organizing a response.
              </p>
            </>
          ) : (
            <Empty>
              No catalogued place lies within the available path corridor. The
              bundled gazetteer has selective coverage.
            </Empty>
          )}
        </section>
      )}
      {back && (
        <section className="panel">
          <div className="eyebrow">
            <Flame size={14} /> SATELLITE INDICATORS
          </div>
          <h2>Source hypotheses</h2>
          {fire ? (
            <>
              <label className="field">
                Candidate detection
                <select
                  value={selected}
                  onChange={(e) => choose(+e.target.value)}
                >
                  {p.evidence.map((f, i) => (
                    <option key={i} value={i}>
                      {f.sensor} · {stamp(f.acquired_at)} · {num(f.gap_km)} km
                    </option>
                  ))}
                </select>
              </label>
              <p>
                {fire.reason} · Acquisition {stamp(fire.acquired_at)}
              </p>
            </>
          ) : (
            <Empty>No time-matched detection available to evaluate.</Empty>
          )}
          <p>
            Local emissions and regional accumulation also remain possible.
            Quantifying their contributions requires independent source
            evidence.
          </p>
        </section>
      )}
    </>
  );
}
export function Parallel({ r, c, update }: Props) {
  const p = r.parallel;
  return (
    <>
      <section className="panel">
        <div className="eyebrow">
          <Clock3 size={14} /> HISTORICAL MATCHING
        </div>
        <h2>Find a cleaner analogue</h2>
        <div className="form-grid">
          <label className="field">
            Comparison window
            <select
              value={c.comparison_period}
              onChange={(e) =>
                update({
                  comparison_period: e.target.value as "hour" | "day",
                  target_day: null,
                })
              }
            >
              <option value="hour">Same UTC hour each day</option>
              <option value="day">Daily means · at least 18 hours</option>
            </select>
          </label>
          <label className="field">
            Selected UTC day
            <select
              value={c.target_day ?? p.days[0] ?? ""}
              onChange={(e) => update({ target_day: e.target.value })}
            >
              {p.days.map((d) => (
                <option key={d}>{d}</option>
              ))}
            </select>
          </label>
          <Range
            label="Wind similarity weight"
            min={0}
            max={5}
            step={0.25}
            value={c.wind_weight}
            onChange={(wind_weight) => update({ wind_weight })}
          />
        </div>
        <p>{p.method}</p>
      </section>
      <section className="panel">
        <h2>Comparable days</h2>
        <p>
          {p.n} earlier candidate days · Target PM2.5 {num(p.target?.pm25)}{" "}
          µg/m³
        </p>
        {p.matches.length ? (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "UTC date",
                    "Weather distance",
                    "PM2.5",
                    "Model difference",
                    "Measured difference",
                    "Fire difference",
                    "Wind",
                    "Humidity",
                    "Rain",
                  ].map((s) => (
                    <th key={s}>{s}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {p.matches.map((m) => (
                  <tr key={m.day}>
                    <td>{m.day}</td>
                    <td>{num(m.distance, 3)}</td>
                    <td>{num(m.hour.pm25)} µg/m³</td>
                    <td>−{num(m.difference)} µg/m³</td>
                    <td>
                      {num(m.ground_difference)} µg/m³ · {m.station_count}{" "}
                      shared stations
                    </td>
                    <td>{num(m.fire_difference)}</td>
                    <td>
                      {num(m.hour.speed)} m/s · {num(m.hour.direction)}°
                    </td>
                    <td>{num(m.hour.rh)}%</td>
                    <td>{num(m.hour.rain)} mm</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty>
            {p.n < 5
              ? "Fewer than five comparable historical days."
              : "No earlier cleaner day met the selected criteria."}
          </Empty>
        )}
        <p>
          Ground and fire differences are target minus match. A dash means
          coverage is insufficient. Lower distance means closer weather
          conditions. Changes in emissions, mixing height and model error are
          possible explanations.
        </p>
      </section>
    </>
  );
}
export function CureLab({ r, c, update }: Props) {
  const actions = c.actions ?? r.actions,
    plan = r.cure;
  function edit(i: number, patch: Partial<Action>) {
    update({
      actions: actions.map((a, j) => (j === i ? { ...a, ...patch } : a)),
    });
  }
  return (
    <>
      <section className="panel">
        <div className="eyebrow">
          <SlidersHorizontal size={14} /> PLANNING SIMULATION
        </div>
        <h2>Community resources</h2>
        <p>
          Editable demonstration assumptions for one planning period. Replace
          costs, baseline activities and PM2.5 factors with local evidence
          before adopting a plan.
        </p>
        <div className="form-grid">
          <Range
            label="Available budget"
            min={0}
            max={150000}
            step={1000}
            value={c.budget}
            unit="₹"
            onChange={(budget) => update({ budget })}
          />
          <Range
            label="Available effort"
            min={0}
            max={240}
            value={c.capacity}
            unit="h"
            onChange={(capacity) => update({ capacity })}
          />
        </div>
      </section>
      <section className="panel">
        <h2>Intervention assumptions</h2>
        {actions.map((a, i) => (
          <details key={a.name} className="intervention">
            <summary>
              <b>{a.name}</b>
              <span>
                ₹{num(a.cost)} · {num(a.activity * a.factor, 2)} kg PM2.5
              </span>
            </summary>
            <div className="form-grid">
              <label className="check-row">
                <input
                  type="checkbox"
                  checked={a.enabled}
                  onChange={(e) => edit(i, { enabled: e.target.checked })}
                />
                Include intervention
              </label>
              <Range
                label="Maximum intensity"
                value={a.intensity}
                min={0}
                max={100}
                step={25}
                unit="%"
                onChange={(intensity) => edit(i, { intensity })}
              />
              <Numeric
                label={"Baseline · " + a.unit}
                value={a.activity}
                max={1e6}
                onChange={(activity) => edit(i, { activity })}
              />
              <Numeric
                label={"Factor · kg PM2.5 / " + a.unit}
                value={a.factor}
                max={100}
                onChange={(factor) => edit(i, { factor })}
              />
              <Numeric
                label="Full cost · ₹"
                value={a.cost}
                min={1}
                max={1000000}
                step="1"
                onChange={(cost) => edit(i, { cost: Math.round(cost) })}
              />
              <Numeric
                label="Full effort · hours"
                value={a.hours}
                min={1}
                max={1000}
                onChange={(hours) => edit(i, { hours: Math.round(hours) })}
              />
              <Range
                label="Factor uncertainty"
                value={a.uncertainty}
                min={0}
                max={1}
                step={0.05}
                onChange={(uncertainty) => edit(i, { uncertainty })}
              />
            </div>
          </details>
        ))}
      </section>
      <section className="panel">
        <div className="eyebrow">
          <Check size={14} /> OPTIMIZED PLAN
        </div>
        <h2>{num(plan.kg, 2)} kg potential avoided PM2.5</h2>
        <p>
          ₹{num(plan.cost)} · {plan.hours} hours · sensitivity range{" "}
          {num(plan.low, 2)}–{num(plan.high, 2)} kg
        </p>
        {plan.selected.length ? (
          plan.selected.map((a) => (
            <div className="line" key={a.name}>
              <b>{a.name}</b>
              <span>
                {a.level}% · {num(a.activity)} {a.unit} · ₹{num(a.cost)} ·{" "}
                {num(a.kg, 2)} kg
              </span>
            </div>
          ))
        ) : (
          <Empty>No enabled implementation level fits these constraints.</Empty>
        )}
        <p>
          The solver maximizes estimated PM2.5 mass avoided subject to both
          resource limits. {plan.assumption}
        </p>
        <p>
          Assign an organizer to each selected activity, confirm the baseline
          and obtain independent operational records after implementation.
        </p>
        {r.missions.some(m=>m.plan)&&<Button asChild variant="outline"><Link to="/community#proposed-plan">Organize this plan</Link></Button>}
      </section>
    </>
  );
}
export function LiveMap({ r, city }: { r: Report; city: string }) {
  return (
    <section className="panel">
      <div className="section-head">
        <div className="eyebrow">
          <MapPin size={14} /> ENVIRONMENTAL LAYERS
        </div>
        <Status s={r.mode === "tutorial" ? "simulated" : "current"} />
      </div>
      <FieldMap place={r.place} r={r} full city={city} />
      <div className="legend">
        <span>
          <i />
          Analysis location
        </span>
        <span>
          <i />
          Ground stations
        </span>
        <span>
          <i />
          Thermal signals
        </span>
      </div>
      <p>
        {r.truth.kind} · {r.truth.confidence.geography} · {r.fires.length}{" "}
        displayed satellite detections
      </p>
    </section>
  );
}
