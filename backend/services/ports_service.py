import math
import os
import json
from dataclasses import dataclass
from typing import List, Dict, Optional

from backend.services.osm_service import OVERPASS_URL, _load_persistent_cache, _save_persistent_cache
import requests



# MVP: candidate ports near Danau Toba area
DANAU_TOBA_BBOX = {
    "south": 2.30,
    "west": 98.40,
    "north": 2.90,
    "east": 99.00,
}


@dataclass
class PortCandidate:
    name: str
    lat: float
    lng: float
    score: float = 0.0
    source: str = "osm"


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    R = 6371
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlng / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def _build_overpass_ports_query(bbox: Dict[str, float]) -> str:
    s, w, n, e = bbox["south"], bbox["west"], bbox["north"], bbox["east"]

    # Overpass: try to capture ports/harbours/pier/ferry terminals.
    # Note: coverage may vary by region.
    return f"""
[out:json][timeout:45];
(
  node["harbour"]({s},{w},{n},{e});
  node["man_made"~"^(pier|breakwater|pier|port)$"]({s},{w},{n},{e});
  way["man_made"~"^(pier|breakwater|pier|port)$"]({s},{w},{n},{e});
  relation["man_made"~"^(pier|breakwater|pier|port)$"]({s},{w},{n},{e});

  node["amenity"="ferry_terminal"]({s},{w},{n},{e});
  way["amenity"="ferry_terminal"]({s},{w},{n},{e});
  relation["amenity"="ferry_terminal"]({s},{w},{n},{e});

  node["ferry_terminal"]({s},{w},{n},{e});
  way["ferry_terminal"]({s},{w},{n},{e});
  relation["ferry_terminal"]({s},{w},{n},{e});

  node["waterway"~"^(riverbank|dock|turning_circle)$"]({s},{w},{n},{e});
  way["waterway"~"^(riverbank|dock|turning_circle)$"]({s},{w},{n},{e});
);

out center tags;
""".strip()


def fetch_osm_ports(
    bbox: Optional[Dict[str, float]] = None,
    use_cache: bool = True,
    limit: int = 30,
) -> List[Dict]:
    # Fallback ports (static) in case Overpass is rate-limited/timeouts.
    static_ports_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data",
        "ports_static.json",
    )

    def _load_static_ports() -> List[Dict]:
        try:
            with open(static_ports_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    """Fetch port/harbour/pier candidates from OSM via Overpass.

    Returns list of dicts: {name, lat, lng, source}
    """

    bbox = bbox or DANAU_TOBA_BBOX
    cache_key = f"osm_ports_{bbox['south']}_{bbox['west']}_{bbox['north']}_{bbox['east']}"

    if use_cache:
        cached = _load_persistent_cache()
        # If persistent cache is global for tourism POIs, we can't reliably reuse it.
        # MVP: no-op if not present.
        if cached:
            # we don't know format; skip.
            pass

    query = _build_overpass_ports_query(bbox)

    try:
        res = requests.post(
            OVERPASS_URL,
            data={"data": query},
            timeout=60,
            headers={"User-Agent": "TobaAI/1.0"},
        )
        res.raise_for_status()
        data = res.json()
    except Exception as e:
        print(f"OSM ports fetch error: {e}")
        static_ports = _load_static_ports()
        if static_ports:
            return static_ports[:limit]
        return []


    elements = data.get("elements", [])
    seen = set()
    out: List[Dict] = []

    for el in elements:
        tags = el.get("tags", {})
        name = tags.get("name") or tags.get("ref") or tags.get("id")
        if not name:
            continue

        lat = None
        lng = None
        if el.get("type") == "node":
            lat = el.get("lat")
            lng = el.get("lon")
        elif "center" in el:
            lat = el["center"].get("lat")
            lng = el["center"].get("lon")
        if lat is None or lng is None:
            continue

        key = str(name).lower().strip()
        if key in seen:
            continue
        seen.add(key)

        # Best-effort metadata from OSM
        description = (
            tags.get("description")
            or tags.get("comment")
            or tags.get("note")
            or ""
        )

        opening_hours = tags.get("opening_hours") or tags.get("opening_hours:collection") or ""

        # Dummy placeholders so frontend always has fields
        out.append({
            "name": name,
            "lat": float(lat),
            "lng": float(lng),
            "source": "osm",
            "description": description or "Deskripsi tidak tersedia dari sumber OSM.",
            "opening_hours": opening_hours or "Jam buka tidak tersedia.",
        })

    # Basic sort stability (by name)
    out.sort(key=lambda x: x["name"])

    return out[:limit]
