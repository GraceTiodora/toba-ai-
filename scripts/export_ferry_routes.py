"""
Export ferry routes and ports from Overpass (Overpass Turbo) into a JSON file
Usage:
  python scripts/export_ferry_routes.py --lat 2.7523 --lng 98.7441 --radius 40000 --out backend/data/ferry_routes_export.json

Defaults target Danau Toba if no coords passed.

Output structure (JSON):
{
  "routes": [ { id, name, geometry: [[lat,lng],...], distance_km, duration_min, tags, ports_estimated... } ],
  "ports": [ { id, name, lat, lng, tags } ]
}

Notes:
- The script queries Overpass API for elements with "route=ferry" and common port tags.
- It will try to infer start/end ports from geometry where explicit ports are not available.
- Requires `requests` (pip install requests).
"""

import argparse
import json
import math
import time
from typing import List, Dict

import requests

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def haversine_km(a, b):
    lat1, lon1 = a
    lat2, lon2 = b
    R = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a_h = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a_h), math.sqrt(1 - a_h))
    return R * c


def path_length_km(coords: List[List[float]]) -> float:
    if not coords or len(coords) < 2:
        return 0.0
    s = 0.0
    for i in range(1, len(coords)):
        s += haversine_km(coords[i - 1], coords[i])
    return s


def build_overpass_query(lat: float, lng: float, radius: int) -> str:
    # Query ferry routes (relations/ways) and common ferry/port nodes
    q = f"""
[out:json][timeout:60];
(
  relation["route"="ferry"](around:{radius},{lat},{lng});
  way["route"="ferry"](around:{radius},{lat},{lng});
  node["amenity"="ferry_terminal"](around:{radius},{lat},{lng});
  node["harbour"](around:{radius},{lat},{lng});
  node["port"](around:{radius},{lat},{lng});
  node["seaport"](around:{radius},{lat},{lng});
);
out body geom qt;
"""
    return q


def parse_overpass_response(data: Dict) -> Dict:
    elements = data.get("elements", [])
    ports = []
    routes = []

    nodes_by_id = {}
    ways_by_id = {}

    # Collect nodes and ways
    for el in elements:
        el_type = el.get("type")
        if el_type == "node":
            nodes_by_id[el.get("id")] = el
        elif el_type == "way":
            ways_by_id[el.get("id")] = el

    # Ports: nodes with tags suggesting harbour/port/ferry terminal
    for el in elements:
        if el.get("type") == "node":
            tags = el.get("tags", {})
            if any(k in tags for k in ("amenity", "harbour", "port", "seaport")):
                ports.append({
                    "id": f"node/{el.get('id')}",
                    "name": tags.get("name") or tags.get("ref") or "",
                    "lat": el.get("lat"),
                    "lng": el.get("lon"),
                    "tags": tags,
                })

    # Routes: relation or way with route=ferry
    for el in elements:
        if el.get("type") in ("relation", "way"):
            tags = el.get("tags", {})
            if tags.get("route") == "ferry":
                geom = []
                # Overpass returns geometry for ways as list of {lat,lon}
                if el.get("geometry"):
                    geom = [[g.get("lat"), g.get("lon")] for g in el.get("geometry")]
                else:
                    # For relation try to piece together member geometries (best-effort)
                    members = el.get("members", [])
                    for m in members:
                        if m.get("type") == "way" and m.get("geometry"):
                            geom.extend([[g.get("lat"), g.get("lon")] for g in m.get("geometry")])
                # If still empty, skip
                if not geom:
                    continue
                dist = path_length_km(geom)
                # Estimate duration: assume avg ferry speed 28 km/h
                duration_min = max(1, int((dist / 28.0) * 60))
                routes.append({
                    "id": f"{el.get('type')}/{el.get('id')}",
                    "name": tags.get("name") or tags.get("ref") or "Ferry route",
                    "geometry": geom,
                    "tags": tags,
                    "distance_km": round(dist, 2),
                    "duration_min": duration_min,
                })

    return {"routes": routes, "ports": ports}


def export_ferry_routes(lat: float, lng: float, radius: int, out_path: str):
    print(f"Querying Overpass around {lat},{lng} radius={radius}m ...")
    q = build_overpass_query(lat, lng, radius)
    headers = {"User-Agent": "TobaAI/1.0 (+https://example.com)", "Accept": "application/json"}
    resp = requests.post(OVERPASS_URL, data={"data": q}, headers=headers, timeout=120)
    if resp.status_code != 200:
        raise RuntimeError(f"Overpass API error: {resp.status_code} {resp.text[:200]}")
    data = resp.json()
    parsed = parse_overpass_response(data)

    # Attempt to infer start/end ports for each route if possible
    ports = parsed.get("ports", [])
    for route in parsed.get("routes", []):
        geom = route.get("geometry", [])
        if geom:
            start = geom[0]
            end = geom[-1]
            route["start_port"] = {
                "lat": start[0],
                "lng": start[1],
                "name": route.get("tags", {}).get("from") or "Start Point",
            }
            route["end_port"] = {
                "lat": end[0],
                "lng": end[1],
                "name": route.get("tags", {}).get("to") or "End Point",
            }
        # Try to attach nearest known port from ports list
        if ports:
            # find nearest port to start
            min_s = None
            min_e = None
            for p in ports:
                pd = haversine_km((route["start_port"]["lat"], route["start_port"]["lng"]), (p["lat"], p["lng"]))
                pe = haversine_km((route["end_port"]["lat"], route["end_port"]["lng"]), (p["lat"], p["lng"]))
                if min_s is None or pd < min_s[0]:
                    min_s = (pd, p)
                if min_e is None or pe < min_e[0]:
                    min_e = (pe, p)
            # Accept if within 5km
            if min_s and min_s[0] < 5:
                route["start_port"] = {"name": min_s[1]["name"], "lat": min_s[1]["lat"], "lng": min_s[1]["lng"], "id": min_s[1]["id"]}
            if min_e and min_e[0] < 5:
                route["end_port"] = {"name": min_e[1]["name"], "lat": min_e[1]["lat"], "lng": min_e[1]["lng"], "id": min_e[1]["id"]}

    output = {
        "generated_at": int(time.time()),
        "query_center": {"lat": lat, "lng": lng, "radius_m": radius},
        "routes": parsed.get("routes", []),
        "ports": parsed.get("ports", []),
    }

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Exported {len(output['routes'])} ferry routes and {len(output['ports'])} ports to {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Export ferry routes from Overpass API to JSON")
    parser.add_argument("--lat", type=float, default=2.7523, help="Center latitude (default Parapat)")
    parser.add_argument("--lng", type=float, default=98.7441, help="Center longitude (default Parapat)")
    parser.add_argument("--radius", type=int, default=40000, help="Radius in meters to search (default 40000)")
    parser.add_argument("--out", type=str, default="backend/data/ferry_routes_export.json", help="Output JSON path")

    args = parser.parse_args()
    export_ferry_routes(args.lat, args.lng, args.radius, args.out)


if __name__ == "__main__":
    main()
