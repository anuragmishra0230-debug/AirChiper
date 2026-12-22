export type Place = { lat: number; lon: number };
export type Hour = {
  valid_at: string;
  pm25: number | null;
  pm10: number | null;
  no2: number | null;
  so2: number | null;
  o3: number | null;
  co: number | null;
  speed: number | null;
  direction: number | null;
  temp: number | null;
  rh: number | null;
  rain: number | null;
};
export type Source = {
  source: string;
  status: string;
  detail: string;
  retrieved_at: string | null;
  model: string | null;
  resolution: string | null;
  initialized_at: string | null;
  grid: Place | null;
};
export type Reading = Place & {
  source: string;
  station: string;
  origin: string;
  operator: string | null;
  origin_id: string | null;
  pollutant: string;
  value: number | null;
  unit: string;
  minutes: number | null;
  observed_at: string | null;
  reported_at: string | null;
  retrieved_at: string;
  record_id: string;
  normalized: number | null;
  flags: string[];
  note: string;
  accepted: boolean;
};
export type Truth = {
  calibrated_regional: number | null;
  value: number | null;
  kind: string;
  valid_at: string | null;
  count: number;
  interval: number[];
  audit: Reading[];
  regional: number | null;
  model_valid_at: string | null;
  confidence: Record<string, string>;
};
export type Fire = Place & {
  acquired_at: string;
  sensor: string;
  confidence: string;
};
export type Point = Place & {
  at: string;
  speed: number | null;
  direction: number | null;
};
export type Path = {
  communities: (Place & {
    name: string;
    country: string;
    km: number;
    hour: number;
  })[];
  paths: Point[][];
  status: string;
  evidence: (Fire & { gap_km: number; reason: string; supported: boolean })[];
};
export type Action = {
  name: string;
  unit: string;
  activity: number;
  factor: number;
  cost: number;
  hours: number;
  enabled: boolean;
  intensity: number;
  uncertainty: number;
};
export type Controls = {
  excluded: string[];
  hours: number;
  direction_delta: number;
  target_day: string | null;
  wind_weight: number;
  comparison_period: "hour" | "day";
  budget: number;
  capacity: number;
  actions: Action[] | null;
};
export type Scenario = Place & {
  preset: string;
  at: string;
  pm25: number;
  pm10: number;
  no2: number;
  so2: number;
  co: number;
  o3: number;
  stale: number;
  stations: boolean;
  disagreement: number;
  speed: number;
  direction: number;
  rain: number;
  rh: number;
  spike: number;
  fire_enabled: boolean;
  fire_lat: number | null;
  fire_lon: number | null;
  fire_age: number;
};
export type Session = {
  replay_at?: string | null;
  session: string;
  scenario: Scenario;
};
export type Mission = {
  plan?: Report['cure'] | null;
  baseline_at?: string | null;
  baseline_ground?: number | null;
  baseline_sites?: string[];
  key: string;
  title: string;
  objective: string;
  organizer: string;
  evidence: string;
};
export type CommunityMission = {
  id: string;
  title: string;
  status: string;
  participants: number;
  evidence: Mission;
  outcomes: {
    id: string;
    description: string;
    reference: string;
    status: string;
  }[];
};
export type Report = {
  replay_at: string | null;
  mode: string;
  place: Place;
  at: string;
  computed_at: string;
  providers: Source[];
  truth: Truth;
  event:
    | (Place & {
        at: string;
        value: number;
        baseline: number;
        excess: number;
        n: number;
        station: string;
      })
    | null;
  rewind: Path;
  shadow: Path;
  parallel: {
    days: string[];
    n: number;
    target: Hour | null;
    method: string;
    matches: {
      station_count: number;
      ground_difference: number | null;
      fire_difference: number | null;
      day: string;
      distance: number;
      difference: number;
      hour: Hour;
    }[];
  };
  cure: {
    selected: {
      name: string;
      level: number;
      cost: number;
      hours: number;
      kg: number;
      low: number;
      high: number;
      unit: string;
      activity: number;
    }[];
    cost: number;
    hours: number;
    kg: number;
    low: number;
    high: number;
    status: string;
    assumption: string;
  };
  actions: Action[];
  missions: Mission[];
  history: Hour[];
  current: Hour | null;
  fires: Fire[];
  aqi: {
    station: string;
    category: string | null;
    aqi: number | null;
    reason: string;
    subindices: Record<string, number>;
  }[];
  accuracy: {
    n: number;
    mae: number | null;
    rmse: number | null;
    status: string;
    calibration: Record<string, unknown> | null;
  };
};
export async function api<T>(
  path: string,
  body?: unknown,
  token?: string,
): Promise<T> {
  const res = await fetch("/api/" + path, {
    method: body === undefined ? "GET" : "POST",
    headers: {
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
      ...(token ? { Authorization: "Bearer " + token } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw Error(
      typeof err.detail === "string"
        ? err.detail
        : JSON.stringify(err.detail ?? res.statusText),
    );
  }
  return res.json();
}
export const stamp = (v: string | null | undefined) =>
  v
    ? new Date(v).toLocaleString("en-GB", {
        timeZone: "UTC",
        day: "2-digit",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
      }) + " UTC"
    : "Unavailable";
export const num = (v: number | null | undefined, d = 1) =>
  v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d });
export const defaults: Controls = {
  excluded: [],
  hours: 12,
  direction_delta: 0,
  target_day: null,
  wind_weight: 1,
  comparison_period: "hour",
  budget: 50000,
  capacity: 80,
  actions: null,
};
