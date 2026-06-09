import requests
import math
from backend.services.location_service import get_location_by_name
from backend.services.ports_service import fetch_osm_ports
from backend.services.waterway_service import fetch_waterway_routes_between



def _haversine_km(lat1, lng1, lat2, lng2):
    """Calculate distance in km between two coordinates."""
    R = 6371
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlng / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def _osrm_route(lng1, lat1, lng2, lat2, alternatives=False):
    """Call OSRM API for driving route."""
    alt_param = "true" if alternatives else "false"
    url = (
        f"http://router.project-osrm.org/route/v1/driving/"
        f"{lng1},{lat1};{lng2},{lat2}"
        f"?overview=full&geometries=geojson&alternatives={alt_param}"
    )
    try:
        # Keep this short because /chat can call route preview multiple times.
        res = requests.get(url, timeout=15)
        data = res.json()
        if data.get("code") != "Ok" or not data.get("routes"):
            return None
        return data
    except Exception as e:
        print(f"OSRM error: {e}")
        return None


def _nominatim_geocode(query):
    """Geocode address using Nominatim."""
    try:
        # Try broader geocode first; query may already include a specific place.
        url = (
            "https://nominatim.openstreetmap.org/search"
            f"?q={query.replace(' ', '+')}&format=json&limit=1&countrycodes=id"
        )
        # Short timeout to avoid blocking /chat.
        res = requests.get(url, headers={"User-Agent": "TobaAI/1.0"}, timeout=10)
        data = res.json()
        if data:
            return {"lat": float(data[0]["lat"]), "lng": float(data[0]["lon"])}

        # Fallback with Danau Toba context to increase chance of matching within area.
        url = (
            "https://nominatim.openstreetmap.org/search"
            f"?q={query.replace(' ', '+')}+Danau+Toba&format=json&limit=1&countrycodes=id"
        )
        res = requests.get(url, headers={"User-Agent": "TobaAI/1.0"}, timeout=10)
        data = res.json()
        if data:
            return {"lat": float(data[0]["lat"]), "lng": float(data[0]["lon"])}
    except Exception as e:
        print(f"Geocoding error: {e}")
    return None


def _score_route(route_data, weather=None, crowd=None):
    """Score a single route with multiple factors."""
    distance = route_data.get("distance", 0)
    duration = route_data.get("duration", 0)
    
    # Get geometry for complexity analysis
    geometry = route_data.get("geometry", {})
    coordinates = geometry.get("coordinates", []) if isinstance(geometry, dict) else []
    
    # Calculate turns (simplified: count direction changes)
    turns = 0
    if len(coordinates) > 2:
        for i in range(2, len(coordinates)):
            prev = coordinates[i-1]
            curr = coordinates[i]
            if len(prev) >= 2 and len(curr) >= 2:
                # Simple direction change detection
                dlat1 = prev[1] - coordinates[i-2][1]
                dlng1 = prev[0] - coordinates[i-2][0]
                dlat2 = curr[1] - prev[1]
                dlng2 = curr[0] - prev[0]
                
                # Check if direction changed significantly
                angle1 = math.atan2(dlng1, dlat1) if (dlat1 != 0 or dlng1 != 0) else 0
                angle2 = math.atan2(dlng2, dlat2) if (dlat2 != 0 or dlng2 != 0) else 0
                angle_diff = abs(angle2 - angle1)
                if angle_diff > 0.5:  # ~30 degrees
                    turns += 1
    
    # Normalize metrics (0-1, higher is better)
    max_distance = 50000  # 50km
    max_duration = 3600   # 1 hour
    max_turns = 50
    
    distance_score = max(0, 1 - (distance / max_distance))
    duration_score = max(0, 1 - (duration / max_duration))
    simplicity_score = max(0, 1 - (turns / max_turns))
    
    # Weather and crowd bonuses
    weather_score = 0.5
    if weather:
        condition = weather.get("condition", "")
        if condition in ["Sunny", "Clear"]:
            weather_score = 1.0
        elif condition == "Cloudy":
            weather_score = 0.8
        elif condition in ["Light Rain", "Foggy"]:
            weather_score = 0.5
        else:
            weather_score = 0.3
    
    crowd_score = 0.5
    if crowd:
        level = crowd.get("level", "sedang")
        if level == "sepi":
            crowd_score = 1.0
        elif level == "sedang":
            crowd_score = 0.7
        else:
            crowd_score = 0.4
    
    # Weighted composite score
    weights = {
        "duration": 0.35,
        "distance": 0.15,
        "simplicity": 0.15,
        "weather": 0.10,
        "crowd": 0.10,
        "elevation": 0.15
    }
    
    # Elevation is hard to get without extra API, use simplicity as proxy
    elevation_score = simplicity_score
    
    composite = (
        duration_score * weights["duration"] +
        distance_score * weights["distance"] +
        simplicity_score * weights["simplicity"] +
        elevation_score * weights["elevation"] +
        weather_score * weights["weather"] +
        crowd_score * weights["crowd"]
    )
    
    return {
        "score": round(composite, 3),
        "distance_km": round(distance / 1000, 1),
        "duration_min": round(duration / 60, 1),
        "turns": turns,
        "distance_score": round(distance_score, 3),
        "duration_score": round(duration_score, 3),
        "simplicity_score": round(simplicity_score, 3),
        "weather_score": round(weather_score, 3),
        "crowd_score": round(crowd_score, 3)
    }


def calculate_multimodal_route(lat, lng, destination_name, area=None, weather=None, crowd=None, port_limit: int = 3, speed_kmh_water: float = 18.0):
    """MVP multimodal kapal: driving(start→portA) + water(portA→portB) + driving(portB→end).

    Returns dict compatible with current frontend expectations.
    """

    # Resolve destination coordinates.
    # Primary: local locations database.
    dest = get_location_by_name(destination_name)
    if dest:
        dest_lat = dest.get("lat")
        dest_lng = dest.get("lng")
    else:
        # Fallback: geocode via Nominatim (so multimodal kapal bisa dicoba walau locations.json kosong).
        geo = _nominatim_geocode(destination_name)
        if not geo:
            return {"error": f"Destinasi '{destination_name}' tidak ditemukan"}
        dest_lat = geo["lat"]
        dest_lng = geo["lng"]


    # Driving start->dest (fallback if ports are missing)
    osrm_data_direct = _osrm_route(lng, lat, dest_lng, dest_lat, alternatives=True)

    # Fetch port candidates from OSM around Danau Toba
    ports = fetch_osm_ports(limit=60)
    if not ports:
        # fallback direct
        if not osrm_data_direct:
            return {"error": "Gagal mendapatkan rute langsung dan tidak ada kandidat pelabuhan"}
        # score like road
        alternatives = []
        for i, route in enumerate(osrm_data_direct["routes"]):
            scored = _score_route(route, weather, crowd)
            scored.update({"index": i, "path": route["geometry"]["coordinates"], "is_best": False})
            alternatives.append(scored)
        alternatives.sort(key=lambda x: x["score"], reverse=True)
        alternatives[0]["is_best"] = True
        best = alternatives[0]
        return {
            "start": {"lat": lat, "lng": lng},
            "end": {"lat": dest_lat, "lng": dest_lng},
            "destination_name": destination_name,
            "route_count": len(alternatives),
            "best": {**best, "mode": "driving", "segments": [{"type": "driving", "geometry": best["path"]}]},
            "alternatives": alternatives,
            "waypoints": osrm_data_direct.get("waypoints", []),
            "mode": "driving",
        }

    # Pick top candidates near start and near destination
    def dist_to_port(p):
        return _haversine_km(lat, lng, p["lat"], p["lng"])

    def dist_to_dest(p):
        return _haversine_km(dest_lat, dest_lng, p["lat"], p["lng"])

    start_ports = sorted(ports, key=dist_to_port)[:port_limit]
    end_ports = sorted(ports, key=dist_to_dest)[:port_limit]

    best = None

    # Helper: estimate water duration using simple heuristic and penalty by distance
    # (We don't have real ferry schedule; this is to still bias towards reasonable port pairs.)
    def estimate_water_duration_min(p1, p2):
        water_km_local = _haversine_km(p1["lat"], p1["lng"], p2["lat"], p2["lng"])
        # MVP speeds: Danau Toba tends to have slower/variable travel
        speed = max(speed_kmh_water, 6.0)
        return (water_km_local / speed) * 60.0

    for i, p1 in enumerate(start_ports):
        for j, p2 in enumerate(end_ports):

            if p1["name"].lower().strip() == p2["name"].lower().strip():
                continue

            # Driving start -> portA
            road1 = _osrm_route(lng, lat, p1["lng"], p1["lat"], alternatives=False)
            if not road1 or not road1.get("routes"):
                continue
            r1 = road1["routes"][0]
            # Driving portB -> end
            road2 = _osrm_route(p2["lng"], p2["lat"], dest_lng, dest_lat, alternatives=False)
            if not road2 or not road2.get("routes"):
                continue
            r2 = road2["routes"][0]

            # Water segment duration (straight-line approximation)
            water_km = _haversine_km(p1["lat"], p1["lng"], p2["lat"], p2["lng"])
            water_duration_min = (water_km / max(speed_kmh_water, 1e-6)) * 60.0

            total_duration_min = (r1.get("duration", 0) / 60.0) + water_duration_min + (r2.get("duration", 0) / 60.0)
            total_distance_m = (r1.get("distance", 0) + r2.get("distance", 0))

            # Build combined geometry for UI
            # - driving: road1 + road2
            # - water: try to fetch waterway polyline (best-effort). If none, fallback to straight line.

            water_geom = []
            # Water bbox around endpoints (small)
            bbox = {
                "south": min(p1["lat"], p2["lat"]) - 0.02,
                "north": max(p1["lat"], p2["lat"]) + 0.02,
                "west": min(p1["lng"], p2["lng"]) - 0.03,
                "east": max(p1["lng"], p2["lng"]) + 0.03,
            }

            water_lines = fetch_waterway_routes_between(
                bbox,
                p1["lat"],
                p1["lng"],
                p2["lat"],
                p2["lng"],
                # Fewer candidates to keep /chat responsive.
                max_candidates=2,
            )
            if water_lines:
                # choose first/best scored polyline
                water_geom = water_lines[0]
            else:
                # fallback: straight line (at least shows water segment)
                water_geom = [(p1["lat"], p1["lng"]), (p2["lat"], p2["lng"])]

            # Road coordinates for Leaflet need [lng,lat] order expected by MapView conversion later.
            geom = []
            geom.extend(r1.get("geometry", {}).get("coordinates", []))

            # Attach water as lat/lng coords; MapView doesn't understand segments, but it will plot `geometry`
            # only if it is [lng,lat]. We'll convert water_geom to [lng,lat] and append.
            # (This makes kapal mode visually show a continuous line.)
            for lat_w, lng_w in water_geom:
                geom.append([lng_w, lat_w])

            geom.extend(r2.get("geometry", {}).get("coordinates", []))

            candidate = {
                "mode": "multimodal",
                "water_km": round(water_km, 1),
                "water_duration_min": round(water_duration_min, 1),
                "total_duration_min": round(total_duration_min, 1),
                "total_distance_km": round(total_distance_m / 1000.0, 1),
                "segments": [
                    {"type": "driving", "label": "Mobil ke pelabuhan", "geometry": r1.get("geometry", {}).get("coordinates", [])},
                    {"type": "water", "label": "Kapal (estimasi)", "from": p1, "to": p2},
                    {"type": "driving", "label": "Mobil dari pelabuhan", "geometry": r2.get("geometry", {}).get("coordinates", [])},
                ],
                # Map to existing fields for compatibility
                "path": geom,
                "distance_km": round(total_distance_m / 1000.0, 1),
                "duration_min": round(total_duration_min, 1),
            }

            if best is None or candidate["total_duration_min"] < best["total_duration_min"]:
                best = candidate

    if not best:
        # fallback direct
        if osrm_data_direct and osrm_data_direct.get("routes"):
            alts = []
            for i, route in enumerate(osrm_data_direct["routes"]):
                scored = _score_route(route, weather, crowd)
                scored.update({"index": i, "path": route["geometry"]["coordinates"], "is_best": False})
                alts.append(scored)
            alts.sort(key=lambda x: x["score"], reverse=True)
            alts[0]["is_best"] = True
            best_road = alts[0]
            return {
                "start": {"lat": lat, "lng": lng},
                "end": {"lat": dest_lat, "lng": dest_lng},
                "destination_name": destination_name,
                "route_count": len(alts),
                "best": {**best_road, "mode": "driving", "segments": [{"type": "driving", "geometry": best_road["path"]}]},
                "alternatives": alts,
                "waypoints": osrm_data_direct.get("waypoints", []),
                "mode": "driving",
            }
        return {"error": "Gagal menghitung rute multimodal"}

    best["labels"] = ["tercepat", "rute kapal (MVP)"]

    return {
        "start": {"lat": lat, "lng": lng},
        "end": {"lat": dest_lat, "lng": dest_lng},
        "destination_name": destination_name,
        "route_count": 1,
        "best": best,
        "alternatives": [best],
        "waypoints": [],
        "mode": "multimodal",
        "explanation": f"⛴️ Menggunakan rute multimodal (estimasi kapal) dari pelabuhan terdekat ke destinasi." ,
    }


def calculate_smart_route(lat, lng, destination_name, area=None, weather=None, crowd=None, transport_mode: str = "driving"):

    """
    Calculate smart route (road).
    
    Args:
        lat: start latitude
        lng: start longitude  
        destination_name: name of destination
        area: destination area (e.g., "Samosir", "Simalungun")
        weather: optional weather data for scoring
        crowd: optional crowd data for scoring
    
    Returns:
        dict with route info, alternatives, and smart explanation
    """
    # 1. Resolve destination coordinates
    dest = get_location_by_name(destination_name)
    
    if dest:
        dest_lat = dest.get("lat")
        dest_lng = dest.get("lng")
        dest_area = area or dest.get("area")
    else:
        # Fallback: geocode via Nominatim
        geo = _nominatim_geocode(destination_name)
        if geo:
            dest_lat = geo["lat"]
            dest_lng = geo["lng"]
            dest_area = area
        else:
            return {"error": f"Destinasi '{destination_name}' tidak ditemukan"}
    
    # 2. Get OSRM route with alternatives
    osrm_data = _osrm_route(lng, lat, dest_lng, dest_lat, alternatives=True)
    
    if not osrm_data:
        return {"error": "Gagal mendapatkan rute dari OSRM"}
    
    # 3. Score each alternative
    alternatives = []
    for i, route in enumerate(osrm_data["routes"]):
        scored = _score_route(route, weather, crowd)
        scored.update({
            "index": i,
            "path": route["geometry"]["coordinates"],
            "is_best": False
        })
        alternatives.append(scored)
    
    # 4. Determine best route
    alternatives.sort(key=lambda x: x["score"], reverse=True)
    alternatives[0]["is_best"] = True
    
    # 5. Assign labels
    if len(alternatives) > 0:
        best = alternatives[0]
        labels = []
        
        # Fastest?
        if all(best["duration_min"] <= a["duration_min"] for a in alternatives):
            labels.append("tercepat")
        
        # Shortest?
        if all(best["distance_km"] <= a["distance_km"] for a in alternatives):
            labels.append("terpendek")
        
        # Simplest?
        if all(best["turns"] <= a["turns"] for a in alternatives):
            labels.append("paling nyaman")
        
        # Best overall
        labels.append("rekomendasi terbaik")
        best["labels"] = labels
    
    # 6. Build response
    return {
        "start": {"lat": lat, "lng": lng},
        "end": {"lat": dest_lat, "lng": dest_lng},
        "destination_name": destination_name,
        "route_count": len(alternatives),
        "best": alternatives[0] if alternatives else None,
        "alternatives": alternatives,
        "waypoints": osrm_data.get("waypoints", [])
    }


def calculate_route(lat, lng, destination_name):
    """Legacy wrapper - use calculate_smart_route instead."""
    result = calculate_smart_route(lat, lng, destination_name)
    
    if result.get("error"):
        return result
    
    best = result.get("best", {})
    return {
        "start": result["start"],
        "end": result["end"],
        "path": best.get("path", []),
        "distance": best.get("distance_km", 0) * 1000,
        "duration": best.get("duration_min", 0) * 60,
    }
