"""Regenerate the offline atlas. Development dependencies: httpx, pyshp."""

from pathlib import Path
from io import BytesIO
import hashlib
import json
from zipfile import ZipFile
import httpx
import shapefile

OUT = Path(__file__).resolve().parents[1] / "frontend/public/geography"
OUT.mkdir(parents=True, exist_ok=True)
sources = []


def records(scale, category, name):
    dataset = f"ne_{scale}_{name}"
    url = f"https://naturalearth.s3.amazonaws.com/{scale}_{category}/{dataset}.zip"
    response = httpx.get(url, follow_redirects=True, timeout=90)
    response.raise_for_status()
    sources.append((dataset, url, hashlib.sha256(response.content).hexdigest()))
    with ZipFile(BytesIO(response.content)) as z:
        inputs = {
            ext: BytesIO(z.read(dataset + "." + ext)) for ext in ("shp", "shx", "dbf")
        }
        reader = shapefile.Reader(**inputs, encoding="utf-8")
        yield from reader.iterShapeRecords()


def rounded(c):
    if isinstance(c, (float, int)):
        return round(c, 3)
    return [rounded(x) for x in c]


def write(file, obj):
    temp = OUT / (file + ".tmp")
    temp.write_text(
        json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )
    temp.replace(OUT / file)


def feature(shape, properties):
    geom = shape.__geo_interface__
    return dict(
        type="Feature",
        properties=properties,
        geometry=dict(type=geom["type"], coordinates=rounded(geom["coordinates"])),
    )


world = [
    feature(r.shape, {"name": r.record.as_dict().get("ADMIN", "")})
    for r in records("110m", "cultural", "admin_0_countries")
]
write("world.geojson", dict(type="FeatureCollection", features=world))
cities = []
for r in records("10m", "cultural", "populated_places_simple"):
    row = {k.lower(): v for k, v in r.record.as_dict().items()}
    lon, lat = r.shape.points[0][:2]
    cities.append(
        dict(
            name=row["name"],
            country=row.get("adm0name", ""),
            lat=round(lat, 4),
            lon=round(lon, 4),
            rank=row.get("scalerank", 10),
        )
    )
write("places.json", cities)
rivers = []
for r in records("10m", "physical", "rivers_lake_centerlines"):
    xmin, ymin, xmax, ymax = r.shape.bbox
    if xmax < 65 or xmin > 98 or ymax < 5 or ymin > 38:
        continue
    rivers.append(feature(r.shape, {"name": r.record.as_dict().get("name") or ""}))
write("south-asia-rivers.geojson", dict(type="FeatureCollection", features=rivers))
roads = []
for r in records("10m", "cultural", "roads"):
    xmin, ymin, xmax, ymax = r.shape.bbox
    # Regional roads for the six built-in city views and the hill-village scenario.
    centers = [
        (77.21, 28.61),
        (77.99, 30.46),
        (72.88, 19.08),
        (77.59, 12.97),
        (80.27, 13.08),
        (88.36, 22.57),
        (73.86, 18.52),
    ]
    if any(
        xmin <= lon + 1.7
        and xmax >= lon - 1.7
        and ymin <= lat + 1.3
        and ymax >= lat - 1.3
        for lon, lat in centers
    ):
        roads.append(feature(r.shape, {}))
write("regional-roads.geojson", dict(type="FeatureCollection", features=roads))
attribution = "Made with Natural Earth. Public-domain geographic context. WGS84 degrees. Place coverage is selective.\n\nTerms: https://www.naturalearthdata.com/about/terms-of-use/\n\n"
for name, url, digest in sources:
    attribution += f"{name}\n{url}\nSource archive SHA-256 {digest}\n\n"
(OUT / "SOURCES.txt").write_text(attribution, encoding="utf8")
print(
    f"{len(world)} country features, {len(cities)} places, {len(rivers)} regional river features"
)
