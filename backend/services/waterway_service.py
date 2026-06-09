import requests
from typing import Dict, List, Optional, Tuple

from backend.services.osm_service import OVERPASS_URL


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    # meters
    import math

    R = 6371000
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def _build_overpass_waterways_query(
    bbox: Dict[str, float],
    waterway_types: Optional[List[str]] = None,
) -> str:
    """Fetch waterway polylines inside bbox.

    We target Danau Toba water routing approx via generic waterway objects.
    """
    s, w, n, e = bbox["south"], bbox["west"], bbox["north"], bbox["east"]

    waterway_types = waterway_types or [
        "river",
        "canal",
        "stream",
        "dock",
        "riverbank",
        "turning_circle",
        "harbour",
    ]

    # regex match for waterway values
    # Note: Overpass doesn't support alternation with anchors reliably in all cases; keep simple.
    types_regex = "^(" + "|".join(waterway_types) + ")$"

    return f"""
[out:json][timeout:60];
(
  way["waterway"~"{types_regex}"]({s},{w},{n},{e});
  relation["waterway"~"{types_regex}"]({s},{w},{n},{e});
);
(._;>;);
out body;
""".strip()


def fetch_waterway_routes_between(
    bbox: Dict[str, float],
    from_lat: float,
    from_lng: float,
    to_lat: float,
    to_lng: float,
    max_candidates: int = 5,
) -> List[List[Tuple[float, float]]]:
    """Return best-effort waterway polylines inside bbox.

    This is a heuristic: we return polylines from waterway ways/relation members
    and select those that are geographically close to both endpoints.

    Output format: list of polylines, each polyline is [(lat,lng), ...]
    """

    query = _build_overpass_waterways_query(bbox)

    try:
        res = requests.post(
            OVERPASS_URL,
            data={"data": query},
            timeout=75,
            headers={"User-Agent": "TobaAI/1.0"},
        )
        res.raise_for_status()
        data = res.json()
    except Exception as e:
        print(f"Waterway fetch error: {e}")
        return []

    elements = data.get("elements", [])
    nodes_by_id = {el["id"]: el for el in elements if el.get("type") == "node"}

    ways = [el for el in elements if el.get("type") in {"way", "relation"}]

    def polyline_for_el(el) -> Optional[List[Tuple[float, float]]]:
        # For way: node refs present in geometry via node ids.
        if el.get("type") == "way":
            node_ids = el.get("nodes", [])
            if not node_ids:
                return None
            coords = []
            for nid in node_ids:
                n = nodes_by_id.get(nid)
                if not n:
                    continue
                coords.append((n.get("lat"), n.get("lon")))
            # filter invalid
            coords = [c for c in coords if isinstance(c[0], (int, float)) and isinstance(c[1], (int, float))]
            return coords if len(coords) >= 2 else None

        # relation: we don't reliably reconstruct geometry without more logic.
        # Return None for now.
        return None

    scored: List[Tuple[float, List[Tuple[float, float]]]] = []

    for el in ways:
        pl = polyline_for_el(el)
        if not pl:
            continue

        # distance to endpoints: min distance to any vertex
        d_from = min(_haversine_m(from_lat, from_lng, lat, lng) for lat, lng in pl)
        d_to = min(_haversine_m(to_lat, to_lng, lat, lng) for lat, lng in pl)

        # quick feasibility: both ends not too far (e.g., <10km)
        if d_from > 10000 or d_to > 10000:
            continue

        # score lower is better
        score = d_from + d_to
        scored.append((score, pl))

    scored.sort(key=lambda x: x[0])

    # Deduplicate by approximate start/end
    out: List[List[Tuple[float, float]]] = []
    seen = set()
    for _, pl in scored[:max_candidates]:
        key = (round(pl[0][0], 3), round(pl[0][1], 3), round(pl[-1][0], 3), round(pl[-1][1], 3))
        if key in seen:
            continue
        seen.add(key)
        out.append(pl)

    return out

