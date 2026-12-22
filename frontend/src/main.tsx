import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  NavLink,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Activity,
  AudioWaveform,
  ChevronDown,
  FlaskConical,
  Globe2,
  History,
  Layers3,
  LocateFixed,
  Map,
  MapPin,
  Menu,
  PanelsTopLeft,
  RefreshCw,
  ShieldCheck,
  SlidersHorizontal,
  Users,
  Waypoints,
  Wind,
  X,
} from "lucide-react";
import "@fontsource/barlow/400.css";
import "@fontsource/barlow/500.css";
import "@fontsource/barlow/600.css";
import "@fontsource/barlow/700.css";
import "@fontsource/ibm-plex-mono/400.css";
import "./style.css";
import { api, defaults, stamp } from "./types";
import type { Controls, Place, Report, Session } from "./types";
import { Overview } from "./Overview";
import { CureLab, LiveMap, Parallel, Trajectory, TruthLab } from "./Labs";
import { Tutorial } from "./Tutorial";
import { Community } from "./Community";
import { Button } from "./components/ui/button";
const navItems = [
  {
    url: "/",
    name: "Overview",
    title: "Environmental briefing",
    desc: "Current air quality, regional trends and the evidence behind them.",
    icon: PanelsTopLeft,
  },
  {
    url: "/map",
    name: "Live Map",
    title: "Environmental map",
    desc: "Explore the geographic coverage of ground stations, atmospheric models and satellite signals.",
    icon: Map,
  },
  {
    url: "/truth",
    name: "Truth Inspector",
    title: "Truth Inspector",
    desc: "Trace the evidence, challenge a source and recalculate the estimate.",
    icon: ShieldCheck,
  },
  {
    url: "/rewind",
    name: "Pollution Rewind",
    title: "Pollution Rewind",
    desc: "Investigate the possible route of air arriving during a pollution event.",
    icon: History,
  },
  {
    url: "/shadow",
    name: "Pollution Shadow",
    title: "Pollution Shadow",
    desc: "Explore potential transport pathways under forecast winds.",
    icon: Wind,
  },
  {
    url: "/parallel",
    name: "Parallel Universe",
    title: "Parallel Universe",
    desc: "Compare earlier days with similar weather and lower modeled particulate levels.",
    icon: Layers3,
  },
  {
    url: "/cure",
    name: "Pollution Cure Lab",
    title: "Pollution Cure Lab",
    desc: "Find a feasible intervention plan for a community budget.",
    icon: FlaskConical,
  },
  {
    url: "/community",
    name: "Community Actions",
    title: "Community actions",
    desc: "Organize local action and verify operational outcomes.",
    icon: Users,
  },
];
const cities: Record<string, Place> = {
  "New Delhi": { lat: 28.61, lon: 77.21 },
  Mumbai: { lat: 19.08, lon: 72.88 },
  Bengaluru: { lat: 12.97, lon: 77.59 },
  Chennai: { lat: 13.08, lon: 80.27 },
  Kolkata: { lat: 22.57, lon: 88.36 },
  Pune: { lat: 18.52, lon: 73.86 },
};
const query = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});
function invitation() {
  const u = new URLSearchParams(location.search);
  if (!u.has("cityLat") || !u.has("cityLon")) return null;
  const lat = Number(u.get("cityLat")),
    lon = Number(u.get("cityLon"));
  return Number.isFinite(lat) &&
    Math.abs(lat) <= 89 &&
    Number.isFinite(lon) &&
    Math.abs(lon) <= 180
    ? { lat, lon }
    : null;
}
function App() {
  const { pathname } = useLocation(),
    navigate = useNavigate(),
    invite = useRef(invitation());
  const [city, C] = useState(invite.current ? "Mission location" : "New Delhi"),
    [place, P] = useState<Place>(invite.current ?? cities["New Delhi"]),
    [geo, G] = useState(
      invite.current ? "Invitation location" : "Selected city",
    ),
    [picker, K] = useState(false),
    [custom, A] = useState({ lat: "", lon: "" }),
    [mobile, M] = useState(false);
  const [session, U] = useState<Session | null>(null),
    [rev, V] = useState(0),
    [controls, F] = useState<Controls>(defaults),
    [pending, J] = useState(false),
    [error, E] = useState(""),
    [poll, I] = useState(30),
    [visible, H] = useState(!document.hidden);
  const [applied, Q] = useState(controls);
  useEffect(() => {
    const id = setTimeout(() => Q(controls), 180);
    return () => clearTimeout(id);
  }, [controls]);
  useEffect(() => {
    const fn = () => H(!document.hidden);
    document.addEventListener("visibilitychange", fn);
    return () => document.removeEventListener("visibilitychange", fn);
  }, []);
  function locate() {
    if (!navigator.geolocation) {
      G("Location unavailable · selected city");
      return;
    }
    G("Requesting permission…");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        P({
          lat: Math.round(pos.coords.latitude * 10) / 10,
          lon: Math.round(pos.coords.longitude * 10) / 10,
        });
        C("Device region");
        G("Coarse device location");
        K(false);
      },
      () => G("Location unavailable · selected city"),
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 },
    );
  }
  useEffect(() => {
    if (!invite.current) locate();
  }, []);
  useEffect(() => {
    M(false);
    K(false);
    window.scrollTo(0, 0);
  }, [pathname]);
  const scope = session ? { session: session.session } : { place };
  const result = useQuery({
    queryKey: ["analysis", scope, rev, applied],
    queryFn: () => api<Report>("analysis", { ...scope, controls: applied }),
    refetchInterval: !session && visible ? poll * 1000 : false,
    staleTime: 10000,
    placeholderData: (old, prev) =>
      prev && JSON.stringify(prev.queryKey[1]) === JSON.stringify(scope)
        ? old
        : undefined,
  });
  const r = result.data,
    item = navItems.find((x) => x.url === pathname),
    cityName = session ? "Scenario location" : city,
    loc = r?.place ?? (session ? session.scenario : place);
  async function tutorial() {
    if (session) {
      navigate("/tutorial");
      return;
    }
    J(true);
    E("");
    try {
      const s = await api<Session>("tutorial/session", {});
      U(s);
      F(defaults);
      navigate("/tutorial");
    } catch (e) {
      E(String(e));
    } finally {
      J(false);
    }
  }
  async function exit() {
    if (!session) return;
    try {
      await api("tutorial/exit", { session: session.session });
      U(null);
      F(defaults);
      navigate("/");
    } catch (e) {
      E(String(e));
    }
  }
  const liveProps = r
    ? {
        r,
        c: controls,
        update: (patch: Partial<Controls>) =>
          F((prev) => ({ ...prev, ...patch })),
      }
    : null;
  return (
    <div className="shell">
      <a className="skip" href="#workspace">
        Skip to workspace
      </a>
      {mobile && (
        <button
          className="scrim"
          aria-label="Close navigation"
          onClick={() => M(false)}
        />
      )}
      <aside className={mobile ? "open" : ""}>
        <div className="brand">
          <div className="brand-mark">
            <AudioWaveform size={26} />
          </div>
          <div>
            AeroCipher <b>AI</b>
            <small>ATMOSPHERIC INTELLIGENCE</small>
          </div>
        </div>
        <nav>
          {navItems.map((n, i) => (
            <React.Fragment key={n.url}>
              {[0, 3, 7].includes(i) && (
                <div className="nav-label">
                  {i === 0
                    ? "WORKSPACE"
                    : i === 3
                      ? "INVESTIGATION LABS"
                      : "COMMUNITY"}
                </div>
              )}
              <NavLink
                end
                to={n.url}
                className={({ isActive }) =>
                  isActive ? "nav-item selected" : "nav-item"
                }
              >
                <n.icon size={18} />
                {n.name}
              </NavLink>
            </React.Fragment>
          ))}
        </nav>
        <div className="side-foot">
          <div className="eyebrow">
            <Activity size={15} /> SYSTEM STATUS
          </div>
          <div>
            <i className={"dot " + (result.isError ? "amber" : "")} />
            {result.isError
              ? "API unavailable"
              : result.isFetching
                ? "Synchronizing"
                : "API connected"}
          </div>
          <small>
            {session
              ? "Tutorial session active"
              : `LiveSync every ${poll} seconds`}
          </small>
        </div>
      </aside>
      <div className="main-area">
        <header>
          <button
            className="mobile-menu"
            aria-label="Open navigation"
            onClick={() => M(true)}
          >
            <Menu />
          </button>
          <span className="breadcrumb">
            <Globe2 size={16} />
            Workspace <b>/</b> <strong>{item?.name ?? "Tutorial"}</strong>
          </span>
          <div className="header-actions">
            <button
              className="tutorial-btn"
              disabled={pending}
              onClick={tutorial}
            >
              <FlaskConical size={15} />
              {session ? "Control room" : "Tutorial Mode"}
            </button>
            <div className="header-rule" />
            <div className="location-wrap">
              <button
                className="location-btn"
                disabled={!!session}
                aria-expanded={picker}
                onClick={() => K(!picker)}
              >
                <MapPin size={15} />
                {cityName}
                <ChevronDown size={14} />
              </button>
              {picker && (
                <div className="popover">
                  <label className="field">
                    Reference city
                    <select
                      value={city in cities ? city : ""}
                      onChange={(e) => {
                        C(e.target.value);
                        P(cities[e.target.value]);
                        K(false);
                        G("Selected city");
                      }}
                    >
                      <option disabled value="">
                        Select city
                      </option>
                      {Object.keys(cities).map((name) => (
                        <option key={name}>{name}</option>
                      ))}
                    </select>
                  </label>
                  <button className="text-link" onClick={locate}>
                    <LocateFixed size={16} />
                    Use device location
                  </button>
                  <div className="form-grid">
                    {["lat", "lon"].map((k) => (
                      <label className="field" key={k}>
                        {k === "lat" ? "Latitude" : "Longitude"}
                        <input
                          aria-label={"Custom " + k}
                          type="number"
                          step=".1"
                          value={custom[k as keyof Place]}
                          onChange={(e) =>
                            A({ ...custom, [k]: e.target.value })
                          }
                        />
                      </label>
                    ))}
                  </div>
                  <Button
                    disabled={
                      !custom.lat ||
                      !custom.lon ||
                      Math.abs(+custom.lat) > 89 ||
                      Math.abs(+custom.lon) > 180
                    }
                    onClick={() => {
                      P({
                        lat: Math.round(+custom.lat * 10) / 10,
                        lon: Math.round(+custom.lon * 10) / 10,
                      });
                      C("Selected region");
                      G("Manual location");
                      K(false);
                    }}
                  >
                    Use coordinates
                  </Button>
                  <small>{geo}</small>
                </div>
              )}
            </div>
          </div>
        </header>
        {session && (
          <div className="sim-banner">
            <FlaskConical size={16} />
            SIMULATION MODE — NOT LIVE ENVIRONMENTAL DATA
            <button onClick={exit}>
              Exit Tutorial <X size={14} />
            </button>
          </div>
        )}
        <main id="workspace">
          <div className="page-title">
            <div>
              <div className="eyebrow main-eyebrow">
                <span className="indicator" />
                {session
                  ? "SIMULATION WORKSPACE"
                  : "ENVIRONMENTAL INTELLIGENCE"}
              </div>
              <h1>{item?.title ?? "Tutorial Mode"}</h1>
              <p>
                {item?.desc ??
                  "Control the environmental inputs for a repeatable demonstration."}
              </p>
            </div>
            <button
              className="refresh"
              aria-label="Refresh analysis"
              onClick={() => result.refetch()}
            >
              <RefreshCw
                size={16}
                className={result.isFetching ? "spin" : ""}
              />
              <span>Refresh</span>
            </button>
          </div>
          <div className="context-bar">
            <span>
              <i className={"dot " + (result.isError ? "amber" : "")} />
              {session
                ? session.replay_at
                  ? "Archived replay · " + stamp(session.replay_at)
                  : "Simulation"
                : result.isError
                  ? "Disconnected"
                  : "Live Mode"}
            </span>
            <span>
              <MapPin size={14} />
              {cityName} · {session ? "virtual location" : geo}
            </span>
            <span className="update-stamp">
              Processed {stamp(r?.computed_at)}
            </span>
          </div>
          {(error || result.error) && (
            <div role="alert" className="notice">
              {error || String(result.error)}{" "}
              <button onClick={() => result.refetch()}>Retry</button>
            </div>
          )}
          <motion.div
            key={pathname}
            initial={{ opacity: 0.6, y: 3 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.18 }}
            className="page-content"
          >
            <Routes>
              <Route
                path="/"
                element={<Overview r={r} place={loc} city={cityName} />}
              />
              <Route
                path="/tutorial"
                element={
                  session ? (
                    <Tutorial
                      place={place}
                      session={session}
                      onSession={(s) => {
                        U(s);
                        V((v) => v + 1);
                      }}
                      resetControls={() => F(defaults)}
                    />
                  ) : (
                    <section className="panel">
                      <h2>Start a private simulation</h2>
                      <Button onClick={tutorial}>Start Tutorial Mode</Button>
                    </section>
                  )
                }
              />
              {liveProps && r ? (
                <>
                  <Route
                    path="/map"
                    element={<LiveMap r={r} city={cityName} />}
                  />
                  <Route path="/truth" element={<TruthLab {...liveProps} />} />
                  <Route
                    path="/rewind"
                    element={<Trajectory {...liveProps} back city={cityName} />}
                  />
                  <Route
                    path="/shadow"
                    element={
                      <Trajectory {...liveProps} back={false} city={cityName} />
                    }
                  />
                  <Route
                    path="/parallel"
                    element={<Parallel {...liveProps} />}
                  />
                  <Route path="/cure" element={<CureLab {...liveProps} />} />
                  <Route
                    path="/community"
                    element={<Community r={r} scope={scope} controls={applied} />}
                  />
                </>
              ) : null}
              <Route
                path="*"
                element={
                  <div className="panel">
                    {!r
                      ? "Waiting for the backend analysis…"
                      : "Workspace page unavailable."}
                  </div>
                }
              />
            </Routes>
          </motion.div>
          <footer>
            <span>
              <Waypoints size={15} /> AeroCipher AI
            </span>
            <span className="credits">
              <a href="https://open-meteo.com/">Open-Meteo</a> ·{" "}
              <a href="https://atmosphere.copernicus.eu/">Copernicus CAMS</a> ·{" "}
              <a href="/geography/SOURCES.txt">Natural Earth</a>
            </span>
            <label>
              <SlidersHorizontal size={13} /> LiveSync{" "}
              <select
                aria-label="LiveSync interval"
                value={poll}
                onChange={(e) => I(+e.target.value)}
              >
                {[20, 25, 30].map((n) => (
                  <option key={n} value={n}>
                    {n}s
                  </option>
                ))}
              </select>
            </label>
          </footer>
        </main>
      </div>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={query}>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </QueryClientProvider>,
);
