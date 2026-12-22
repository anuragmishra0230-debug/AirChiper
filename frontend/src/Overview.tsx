import { useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  ArrowUpRight,
  CheckCircle2,
  Cloud,
  Database,
  FlaskConical,
  Layers3,
  MapPin,
  Radio,
  ShieldCheck,
  Wind,
} from "lucide-react";
import { Link } from "react-router-dom";
import { FieldMap } from "./Map";
import { num, stamp } from "./types";
import type { Report, Place } from "./types";
export function Status({ s }: { s: string }) {
  return (
    <span
      className={
        "status " +
        (["available", "simulated", "current", "connected"].includes(s)
          ? "good"
          : s === "needs key" || s === "unconfigured"
            ? "quiet"
            : "warn")
      }
    >
      <i />
      {s}
    </span>
  );
}
export function Sources({ r }: { r: Report }) {
  return (
    <div className="source-list">
      {r.providers.map((p) => (
        <details key={p.source}>
          <summary>
            <Database size={16} />
            <b>{p.source}</b>
            <span>{p.model ?? p.detail}</span>
            <Status s={p.status} />
          </summary>
          <p>
            {p.detail} · Retrieved {stamp(p.retrieved_at)}
            {p.resolution ? " · " + p.resolution : ""}
            {p.model ? " · Initialization " + stamp(p.initialized_at) : ""}
          </p>
        </details>
      ))}
    </div>
  );
}
const pollutantLabels = {
  pm25: "PM2.5",
  pm10: "PM10",
  no2: "NO₂",
  o3: "O₃",
  co: "CO",
  so2: "SO₂",
};
export function Trends({ r }: { r?: Report }) {
  const [field, setField] = useState<keyof typeof pollutantLabels>("pm25"),
    [period, setPeriod] = useState(24);
  const t = r ? new Date(r.at).getTime() : 0;
  const data =
    r?.history
      .filter((h) => {
        const d = t - new Date(h.valid_at).getTime();
        return d >= 0 && d < period * 3600000;
      })
      .map((h) => ({ time: h.valid_at, value: h[field] })) ?? [];
  return (
    <section className="panel trend">
      <div className="section-head">
        <div>
          <div className="eyebrow">
            <Activity size={14} /> TIME SERIES
          </div>
          <h2>Pollutant trends</h2>
        </div>
        <div className="seg">
          {[12, 24, 48].map((n) => (
            <button
              className={n === period ? "active" : ""}
              key={n}
              onClick={() => setPeriod(n)}
            >
              {n}h
            </button>
          ))}
        </div>
      </div>
      <div className="chart-meta">
        <select
          value={field}
          aria-label="Chart pollutant"
          onChange={(e) =>
            setField(e.target.value as keyof typeof pollutantLabels)
          }
        >
          {Object.entries(pollutantLabels).map(([k, v]) => (
            <option value={k} key={k}>
              {v}
            </option>
          ))}
        </select>
        <span>Regional model · µg/m³</span>
      </div>
      {data.some((h) => h.value != null) ? (
        <div className="chart">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={data}
              margin={{ top: 8, left: -18, right: 14, bottom: 0 }}
            >
              <defs>
                <linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#4ad8ab" stopOpacity=".32" />
                  <stop offset="100%" stopColor="#4ad8ab" stopOpacity="0" />
                </linearGradient>
              </defs>
              <CartesianGrid
                vertical={false}
                stroke="#283638"
                strokeDasharray="3 5"
              />
              <XAxis
                dataKey="time"
                tickFormatter={(v) => v.slice(11, 16)}
                minTickGap={35}
                tick={{ fill: "#a1b5b5", fontSize: 12 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                tick={{ fill: "#a1b5b5", fontSize: 12 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  background: "#14252b",
                  border: "1px solid #37524e",
                }}
                labelFormatter={(s) => stamp(String(s))}
              />
              <Area
                type="linear"
                dataKey="value"
                name={pollutantLabels[field]}
                stroke="#65e7b3"
                fill="url(#fade)"
                strokeWidth={2}
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="empty">
          {r
            ? "No modeled hours available for this window."
            : "Retrieving the hourly series…"}
        </div>
      )}
    </section>
  );
}
export function Overview({
  r,
  place,
  city,
}: {
  r?: Report;
  place: Place;
  city: string;
}) {
  const truth = r?.truth,
    c = r?.current;
  const enabled = r?.providers.filter((p) =>
    ["available", "simulated"].includes(p.status),
  ).length;
  return (
    <>
      <div className="brief-grid">
        <section className="reading-panel">
          <div className="eyebrow">
            <i className="dot" /> CURRENT AIR QUALITY
          </div>
          <div className="reading-title">
            <h2>Fine particulate matter</h2>
            <span className="chem">PM2.5</span>
          </div>
          <div className="measurement">
            {num(truth?.value)} <small>µg/m³</small>
          </div>
          <div className="kind">
            <Layers3 size={15} />
            {truth?.kind ?? "Awaiting environmental data"}
          </div>
          <div className="read-stamp">Valid {stamp(truth?.valid_at)}</div>
          <div className="mini-weather">
            <span>
              <Wind size={16} />
              {num(c?.speed)} m/s
            </span>
            <span>
              <Cloud size={16} />
              {num(c?.temp)} °C
            </span>
          </div>
        </section>
        <section className="map-card panel">
          <div className="map-heading">
            <div className="eyebrow">
              <MapPin size={14} /> MONITORING AREA
            </div>
            <Link to="/map" aria-label="Expand environmental map">
              <ArrowUpRight size={19} />
            </Link>
          </div>
          <FieldMap r={r} place={place} city={city} embedded />
          <div className="map-foot">
            <strong>{city}</strong>
            <span>25 km station search</span>
          </div>
        </section>
      </div>
      <div className="lower-grid">
        <Trends r={r} />
        <section className="panel summary">
          <div className="eyebrow">
            <ShieldCheck size={14} /> DATA QUALITY
          </div>
          <h2>Evidence coverage</h2>
          <div className="coverage-row">
            <Radio />
            <div>
              <b>{truth?.count ?? "—"} independent stations</b>
              <p>{truth?.confidence.geography ?? "Checking local coverage"}</p>
            </div>
          </div>
          <div className="coverage-row">
            <Database />
            <div>
              <b>{enabled ?? "—"} available feeds</b>
              <p>
                {r?.mode === "tutorial"
                  ? "Synthetic inputs, isolated session"
                  : "Source-specific collection intervals"}
              </p>
            </div>
          </div>
          <Link className="text-link" to="/truth">
            Open Truth Inspector <ArrowUpRight size={15} />
          </Link>
        </section>
      </div>
      <section className="panel">
        <div className="section-head">
          <div>
            <div className="eyebrow">
              <CheckCircle2 size={14} /> PROVENANCE
            </div>
            <h2>Source activity</h2>
          </div>
        </div>
        {r ? <Sources r={r} /> : <p>Contacting providers…</p>}
      </section>
    </>
  );
}
export function Empty({ children }: { children: React.ReactNode }) {
  return (
    <div className="empty">
      <FlaskConical size={20} />
      {children}
    </div>
  );
}
