"""Geography engine for Florida Storm Copilot.

Provides point-in-zone lookup using shapely, haversine distance,
and shelter filtering by pet/special-needs requirements.
"""

import json
import math
import os

import pandas as pd
import shapely.geometry
import shapely.prepared

# ── Load data once at import time ──────────────────────────────
_DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

# Evacuation zones GeoJSON
with open(os.path.join(_DATA_DIR, "evac_zones.geojson"), encoding="utf-8") as _f:
    _ZONES_GEOJSON = json.load(_f)

# Build prepared polygons for fast point-in-polygon
_ZONE_POLYGONS: list[tuple[str, shapely.prepared.PreparedGeometry]] = []
for feat in _ZONES_GEOJSON["features"]:
    zone_id = feat["properties"]["zone"]
    poly = shapely.geometry.shape(feat["geometry"])
    _ZONE_POLYGONS.append((zone_id, shapely.prepared.prep(poly)))

# Shelters DataFrame
_SHELTERS_DF = pd.read_csv(os.path.join(_DATA_DIR, "shelters.csv"))

# Households DataFrame
_HOUSEHOLDS_DF = pd.read_csv(os.path.join(_DATA_DIR, "households.csv"))


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in km between two lat/lon points."""
    R = 6371.0  # Earth radius in km
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def get_zone_for_point(lat: float, lon: float) -> str | None:
    """Return evacuation zone letter (A–E) for a point, or None if outside all zones."""
    pt = shapely.geometry.Point(lon, lat)
    for zone_id, prepared_poly in _ZONE_POLYGONS:
        if prepared_poly.covers(pt):
            return zone_id
    return None


def nearest_shelters(
    lat: float,
    lon: float,
    n: int = 3,
    pet_friendly: bool | None = None,
    special_needs: bool | None = None,
) -> list[dict]:
    """Return up to *n* nearest shelters sorted by haversine distance.

    Optional filters:
      pet_friendly — if True, only include pet-friendly shelters.
      special_needs — if True, only include special-needs-capable shelters.
    """
    df = _SHELTERS_DF.copy()
    if pet_friendly is True:
        df = df[df["pet_friendly"] == True]
    if special_needs is True:
        df = df[df["special_needs"] == True]

    results = []
    for _, row in df.iterrows():
        dist = haversine_km(lat, lon, row["lat"], row["lon"])
        results.append(
            {
                "name": row["name"],
                "lat": row["lat"],
                "lon": row["lon"],
                "distance_km": round(dist, 2),
                "pet_friendly": bool(row["pet_friendly"]),
                "special_needs": bool(row["special_needs"]),
                "capacity": int(row["capacity"]),
            }
        )

    results.sort(key=lambda r: r["distance_km"])
    return results[:n]


def get_all_households() -> pd.DataFrame:
    """Return the full households dataset."""
    return _HOUSEHOLDS_DF.copy()


def get_demo_addresses() -> dict:
    """Return demo address list from JSON file."""
    with open(os.path.join(_DATA_DIR, "demo_addresses.json"), encoding="utf-8") as f:
        return json.load(f)


def load_storm_track() -> pd.DataFrame:
    """Return hurricane track as DataFrame with parsed datetime."""
    df = pd.read_csv(os.path.join(_DATA_DIR, "ian_2022_track.csv"), comment="#")
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df
