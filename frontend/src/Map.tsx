import { useEffect, useMemo, useState } from "react";
import {
  MapContainer,
  Pane,
  TileLayer,
  GeoJSON,
  Circle,
  CircleMarker,
  Polyline,
  Rectangle,
  Tooltip,
  ZoomControl,
  useMap,
} from "react-leaflet";
import type { GeoJsonObject } from "geojson";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import type { Place, Report, Path } from "./types";
import { stamp, num } from "./types";
import { Crosshair, Layers3 } from "lucide-react";
function View({
  place,
  path,
  full,
}: {
  place: Place;
  path?: Path;
  full: boolean;
}) {
  const map = useMap();
  useEffect(() => {
    const pts = path?.paths.flat().map((p) => L.latLng(p.lat, p.lon)) ?? [];
    if (pts.length > 1)
      map.fitBounds(L.latLngBounds(pts).pad(0.15), {
        animate: false,
        maxZoom: 10,
      });
    else map.setView([place.lat, place.lon], full ? 9 : 8, { animate: false });
    const obs = new ResizeObserver(() => map.invalidateSize());
    obs.observe(map.getContainer());
    return () => obs.disconnect();
  }, [map, place.lat, place.lon, path, full]);
  return null;
}
type City = Place & { name: string; rank: number; country: string };
let contextPromise: Promise<[GeoJsonObject, City[], GeoJsonObject]> | undefined;
let geoPromise: Promise<GeoJsonObject> | undefined;
export function FieldMap({
  r,
  place,
  path,
  full = false,
  step = 48,
  city,
  embedded = false,
}: {
  r?: Report;
  place: Place;
  path?: Path;
  full?: boolean;
  step?: number;
  city: string;
  embedded?: boolean;
}) {
  const [geo, setGeo] = useState<GeoJsonObject>(),
    [layers, toggle] = useState(false),
    [fires, F] = useState(true),
    [stations, S] = useState(true),
    [tiles, T] = useState(false);
  const [context, setContext] =
    useState<[GeoJsonObject, City[], GeoJsonObject]>();
  useEffect(() => {
    contextPromise ??= Promise.all([
      fetch("/geography/south-asia-rivers.geojson").then((r) => r.json()),
      fetch("/geography/places.json").then((r) => r.json()),
      fetch("/geography/regional-roads.geojson").then((r) => r.json()),
    ]);
    contextPromise.then(setContext).catch(() => {});
  }, []);
  const labels = useMemo(
    () =>
      context?.[1]
        .filter(
          (p) =>
            Math.abs(p.lat - place.lat) < 3 && Math.abs(p.lon - place.lon) < 4,
        )
        .sort((a, b) => a.rank - b.rank)
        .slice(0, 65) ?? [],
    [context, place.lat, place.lon],
  );
  useEffect(() => {
    geoPromise ??= fetch("/geography/world.geojson").then((r) => {
      if (!r.ok) throw Error();
      return r.json();
    });
    geoPromise.then(setGeo).catch(() => {});
  }, []);
  const centerIndex = Math.floor((path?.paths.length ?? 0) / 2);
  const live = r?.mode !== "tutorial";
  const [grid, showGrid] = useState(true);
  const cell = r?.providers.find((p) => p.source === "CAMS")?.grid;
  return (
    <div
      className={
        "field-map " + (full ? "large " : "") + (embedded ? "embedded" : "")
      }
    >
      <MapContainer
        center={[place.lat, place.lon]}
        zoom={8}
        zoomControl={false}
        scrollWheelZoom={full}
        attributionControl={true}
        zoomSnap={0.25}
      >
        <View place={place} path={path} full={full} />
        <Pane name="atlas-base" style={{zIndex:350,pointerEvents:'none'}}>
        {geo && (!live || !tiles) && (
          <GeoJSON
            data={geo}
            style={{
              color: "#536d6b",
              weight: 1,
              fillColor: "#213631",
              fillOpacity: 0.7,
            }}
            attribution="Natural Earth"
          />
        )}
        {(!live || !tiles) && context && (
          <GeoJSON
            data={context[2]}
            style={{ color: "#597872", weight: 1, opacity: 0.7 }}
            interactive={false}
          />
        )}
        {(!live || !tiles) && context && (
          <GeoJSON
            data={context[0]}
            style={{ color: "#558b94", weight: 1.4, opacity: 0.65 }}
            interactive={false}
          />
        )}
        </Pane>
        {(!live || !tiles) &&
          labels.map((p) => (
            <CircleMarker
              key={p.name + p.lat}
              center={[p.lat, p.lon]}
              radius={2}
              pathOptions={{ color: "#90aaa6", weight: 1, fillOpacity: 0.8 }}
            >
              <Tooltip
                permanent
                direction="right"
                className="atlas-label"
                offset={[3, 0]}
              >
                {p.name}
              </Tooltip>
            </CircleMarker>
          ))}
        {live && tiles && (
          <TileLayer
            className="street-tiles"
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution='© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
            eventHandlers={{ tileerror: () => T(false) }}
          />
        )}
        {cell && grid && (
          <Rectangle
            bounds={[
              [cell.lat - 0.2, cell.lon - 0.2],
              [cell.lat + 0.2, cell.lon + 0.2],
            ]}
            pathOptions={{
              color: "#70a4c8",
              weight: 1,
              dashArray: "3 6",
              fillOpacity: 0.028,
            }}
          >
            <Tooltip>
              CAMS Global nominal 0.4° grid footprint · PM2.5{" "}
              {num(r?.truth.regional)} µg/m³
            </Tooltip>
          </Rectangle>
        )}
        <Circle
          center={[place.lat, place.lon]}
          radius={25000}
          pathOptions={{
            color: "#5ab49a",
            weight: 1,
            dashArray: "4 7",
            fillColor: "#39c7a0",
            fillOpacity: 0.035,
          }}
        >
          <Tooltip>25 km station search radius</Tooltip>
        </Circle>
        <CircleMarker
          center={[place.lat, place.lon]}
          radius={7}
          pathOptions={{
            color: "#c4ffe7",
            weight: 2,
            fillColor: "#50dba3",
            fillOpacity: 1,
          }}
        >
          <Tooltip>{city} · analysis location</Tooltip>
        </CircleMarker>
        {stations &&
          r?.truth.audit.map((a) => (
            <CircleMarker
              key={a.source + a.station}
              center={[a.lat, a.lon]}
              radius={5}
              pathOptions={{ color: a.accepted ? "#7be9c6" : "#d1ac73" }}
            >
              <Tooltip>
                {a.station} · {a.source} · {num(a.normalized)} µg/m³
              </Tooltip>
            </CircleMarker>
          ))}
        {fires &&
          r?.fires.map((f, i) => (
            <CircleMarker
              key={i}
              center={[f.lat, f.lon]}
              radius={4}
              pathOptions={{ color: "#ff9865", fillOpacity: 0.9 }}
            >
              <Tooltip>
                {f.sensor} · {stamp(f.acquired_at)}
              </Tooltip>
            </CircleMarker>
          ))}
        {path?.paths.map((points, i) => (
          <Polyline
            key={i}
            positions={points.slice(0, step + 1).map((p) => [p.lat, p.lon])}
            pathOptions={{
              color: i === centerIndex ? "#68f9c3" : "#80b1ba",
              weight: i === centerIndex ? 3 : 1.5,
              dashArray: i === centerIndex ? undefined : "5 6",
            }}
          />
        ))}
        {path?.paths[centerIndex]?.slice(1, step + 1).map((p, i) => (
          <CircleMarker
            key={p.at}
            center={[p.lat, p.lon]}
            radius={i + 1 === step ? 6 : 2.5}
            pathOptions={{ color: "#9af4d3", fillOpacity: 1 }}
          >
            <Tooltip>
              Hour {i + 1} · {stamp(p.at)} · {num(p.speed)} m/s
            </Tooltip>
          </CircleMarker>
        ))}
        <ZoomControl position="bottomright" />
      </MapContainer>
      <div className="map-chip">
        <Crosshair size={14} />
        {Math.abs(place.lat).toFixed(2)}° {place.lat >= 0 ? "N" : "S"} /{" "}
        {Math.abs(place.lon).toFixed(2)}° {place.lon >= 0 ? "E" : "W"}
      </div>
      <div className="map-layer">
        <button
          aria-label="Map layers"
          aria-expanded={layers}
          onClick={() => toggle(!layers)}
        >
          <Layers3 size={16} />
        </button>
        {layers && (
          <div>
            {[
              [stations, S, "Stations"],
              [fires, F, "Thermal signals"],
              [grid, showGrid, "Model grid"],
              ...(live ? [[tiles, T, "Street basemap"]] : []),
            ].map(([v, set, label]) => (
              <label key={String(label)}>
                <input
                  type="checkbox"
                  checked={Boolean(v)}
                  onChange={(e) =>
                    (set as (v: boolean) => void)(e.target.checked)
                  }
                />
                {String(label)}
              </label>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
