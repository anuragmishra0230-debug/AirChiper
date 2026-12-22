import { useEffect, useState } from "react";
import {
  FlaskConical,
  Pause,
  Play,
  RotateCcw,
  SkipBack,
  SkipForward,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import type { Place, Scenario, Session } from "./types";
import { api, stamp } from "./types";
import { Button } from "./components/ui/button";
import { Numeric } from "./Labs";
const destinations: Record<string, string> = {
  spike: "/rewind",
  upwind: "/rewind",
  false: "/rewind",
  conflict: "/truth",
  village: "/",
  shadow: "/shadow",
  parallel: "/parallel",
  cure: "/cure",
  community: "/community",
};
export function Tutorial({
  place,
  session,
  onSession,
  resetControls,
}: {
  place: Place;
  session: Session;
  onSession: (s: Session) => void;
  resetControls: () => void;
}) {
  const nav = useNavigate();
  const presets = useQuery({
    queryKey: ["presets"],
    queryFn: () =>
      api<Record<string, { title: string; settings: Scenario }>>(
        "tutorial/scenarios",
      ),
    staleTime: Infinity,
  });
  const [draft, D] = useState(session.scenario),
    [busy, B] = useState(false),
    [error, E] = useState(""),
    [playing, P] = useState(false),
    [speed, S] = useState(1);
  const archived = useQuery({
    queryKey: ["archive", place],
    queryFn: () =>
      api<{ id: string; computed_at: string; region: string }[]>(
        "archive?lat=" + place.lat + "&lon=" + place.lon,
      ),
  });
  async function replay(snapshot: string) {
    if (!snapshot) return;
    P(false);
    B(true);
    try {
      const s = await api<Session>("tutorial/replay", {
        session: session.session,
        snapshot,
      });
      D(s.scenario);
      onSession(s);
      resetControls();
      nav("/");
    } catch (e) {
      E(String(e));
    } finally {
      B(false);
    }
  }
  const keys = Object.keys(presets.data ?? {});
  async function run(s: Scenario, go = false) {
    if (busy) return;
    B(true);
    E("");
    try {
      const next = await api<Session>("tutorial/simulate", {
        session: session.session,
        scenario: s,
      });
      D(next.scenario);
      onSession(next);
      if (go) nav(destinations[s.preset] ?? "/");
    } catch (e) {
      P(false);
      E(String(e));
    } finally {
      B(false);
    }
  }
  function delta(hour: number) {
    return {
      ...draft,
      at: new Date(new Date(draft.at).getTime() + hour * 3600000).toISOString(),
    };
  }
  useEffect(() => {
    if (!playing || busy) return;
    const t = setTimeout(() => void run(delta(1)), 3500 / speed);
    return () => clearTimeout(t);
  }, [playing, busy, draft, speed]);
  async function load(key: string) {
    P(false);
    if (!presets.data) return;
    resetControls();
    await run(presets.data[key].settings);
  }
  async function reset() {
    P(false);
    B(true);
    try {
      const s = await api<Session>("tutorial/reset", {
        session: session.session,
      });
      D(s.scenario);
      onSession(s);
      resetControls();
    } catch (e) {
      E(String(e));
    } finally {
      B(false);
    }
  }
  const fields: [keyof Scenario, string, number, number][] = [
    ["lat", "Latitude", -89, 89],
    ["lon", "Longitude", -180, 180],
    ["pm25", "PM2.5 · µg/m³", 0, 1500],
    ["pm10", "PM10 · µg/m³", 0, 2000],
    ["no2", "NO₂ · µg/m³", 0, 1000],
    ["so2", "SO₂ · µg/m³", 0, 1000],
    ["co", "CO · µg/m³", 0, 10000],
    ["o3", "O₃ · µg/m³", 0, 1000],
    ["stale", "Observation age · h", 0, 120],
    ["disagreement", "Station disagreement · µg/m³", 0, 500],
    ["speed", "Wind speed · m/s", 0, 30],
    ["direction", "Wind from · degrees", 0, 360],
    ["rain", "Rain · mm", 0, 50],
    ["rh", "Relative humidity · %", 0, 100],
    ["spike", "Spike intensity · µg/m³", 0, 500],
    ["fire_age", "Hours before event", -48, 48],
  ];
  return (
    <>
      <section className="panel">
        <div className="eyebrow">
          <FlaskConical size={15} /> OFFLINE SCENARIOS
        </div>
        <h2>Tutorial control room</h2>
        <p>
          Choose a scenario or edit its inputs. Run the analysis to recompute
          the investigation.
        </p>
        <label className="field">
          Scenario preset
          <select
            disabled={busy}
            value={draft.preset}
            onChange={(e) => void load(e.target.value)}
          >
            {keys.map((k) => (
              <option key={k} value={k}>
                {presets.data?.[k].title}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Archived collections for the selected live region
          <select
            disabled={busy || !archived.data?.length}
            value=""
            onChange={(e) => void replay(e.target.value)}
          >
            <option value="">
              {archived.data?.length
                ? "Replay a saved live collection"
                : "No archived collections available"}
            </option>
            {archived.data?.map((a) => (
              <option key={a.id} value={a.id}>
                {stamp(a.computed_at)} · {a.region}
              </option>
            ))}
          </select>
        </label>
        {session.replay_at && (
          <p>
            Replaying the collection from {stamp(session.replay_at)}. Running a
            custom scenario switches to synthetic inputs.
          </p>
        )}
        <div className="toolbar">
          <Button
            variant="outline"
            disabled={busy || !keys.length}
            onClick={() =>
              load(
                keys[
                  (keys.indexOf(draft.preset) - 1 + keys.length) % keys.length
                ],
              )
            }
          >
            <SkipBack size={15} />
            Previous
          </Button>
          <Button
            variant="outline"
            disabled={busy || !keys.length}
            onClick={() =>
              load(keys[(keys.indexOf(draft.preset) + 1) % keys.length])
            }
          >
            Next
            <SkipForward size={15} />
          </Button>
          <Button variant="outline" onClick={() => P(!playing)}>
            {playing ? <Pause size={15} /> : <Play size={15} />}{" "}
            {playing ? "Pause" : "Start clock"}
          </Button>
          <label>
            Speed{" "}
            <select
              aria-label="Simulation speed"
              value={speed}
              onChange={(e) => S(+e.target.value)}
            >
              {[1, 2, 4].map((n) => (
                <option key={n} value={n}>
                  {n}×
                </option>
              ))}
            </select>
          </label>
          <Button variant="outline" disabled={busy} onClick={reset}>
            <RotateCcw size={15} />
            Reset session
          </Button>
          <Button
            variant="outline"
            disabled={busy}
            onClick={() => {
              void reset().then(() => P(true));
            }}
          >
            Restart clock
          </Button>
        </div>
      </section>
      <section className="panel">
        <h2>Scenario inputs</h2>
        <div className="form-grid">
          <label className="field">
            Simulation time · UTC
            <input
              type="datetime-local"
              value={draft.at.slice(0, 16)}
              onChange={(e) => {
                if (e.target.value)
                  D({ ...draft, at: e.target.value + ":00Z" });
              }}
            />
          </label>
          {fields.map(([key, label, min, max]) => (
            <Numeric
              key={key}
              label={label}
              value={Number(draft[key])}
              min={min}
              max={max}
              onChange={(v) => D({ ...draft, [key]: v })}
            />
          ))}
          {[
            ["fire_lat", "Fire latitude", -89, 89],
            ["fire_lon", "Fire longitude", -180, 180],
          ].map(([key, label, min, max]) => (
            <label className="field" key={key}>
              {label} (auto if blank)
              <input
                type="number"
                step="any"
                min={min}
                max={max}
                value={draft[key as "fire_lat" | "fire_lon"] ?? ""}
                onChange={(e) =>
                  D({
                    ...draft,
                    [key]:
                      e.target.value === "" ? null : e.target.valueAsNumber,
                  })
                }
              />
            </label>
          ))}
        </div>
        <div className="check-row">
          <label>
            <input
              type="checkbox"
              checked={draft.stations}
              onChange={(e) => D({ ...draft, stations: e.target.checked })}
            />
            Ground stations
          </label>
          <label>
            <input
              type="checkbox"
              checked={draft.fire_enabled}
              onChange={(e) => D({ ...draft, fire_enabled: e.target.checked })}
            />
            Thermal detection
          </label>
        </div>
        {error && <p role="alert">{error}</p>}
        <Button disabled={busy} onClick={() => run(draft, true)}>
          <Play size={16} />
          {busy ? "Computing…" : "Run analysis"}
        </Button>
      </section>
    </>
  );
}
