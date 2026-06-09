"""
Ferry Route Service - Multi-fallback chain for ferry route lookup
- Primary: Exact route match in ferry_routes.json
- Secondary: Port-to-port fuzzy matching
- Tertiary: Closest destination port with estimated crossing
- Fallback: Generic multimodal estimate
"""

import json
import os
import math
from typing import Optional, Dict, List, Tuple


# Load ferry routes at module init
FERRY_ROUTES_FILE = os.path.join(os.path.dirname(__file__), "../data/ferry_routes.json")

def _load_ferry_routes():
    """Load ferry routes from JSON file."""
    try:
        with open(FERRY_ROUTES_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data.get("routes", []), data.get("ports", [])
    except Exception as e:
        print(f"[WARN] Ferry routes load error: {e}")
        return [], []


FERRY_ROUTES, FERRY_PORTS = _load_ferry_routes()


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate distance in km between two coordinates."""
    R = 6371
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlng / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def _normalize_location(location: str) -> str:
    """Normalize location name for matching."""
    if not location:
        return ""
    return location.lower().strip().replace(" ", "")


def _find_closest_port(lat: float, lng: float) -> Optional[Dict]:
    """Find closest port to given coordinates."""
    if not FERRY_PORTS:
        return None
    
    closest = None
    min_distance = float('inf')
    
    for port in FERRY_PORTS:
        dist = _haversine_km(lat, lng, port["lat"], port["lng"])
        if dist < min_distance:
            min_distance = dist
            closest = port
    
    return closest if min_distance < 50 else None  # Max 50km for "close"


def _find_port_by_name(location: str) -> Optional[Dict]:
    """Find port by location name (fuzzy matching). Handles both old and Overpass formats."""
    normalized = _normalize_location(location)
    
    for port in FERRY_PORTS:
        # Handle both old format (area) and Overpass format (name only)
        area = port.get("area", "")
        name = port.get("name", "")
        
        # Try matching against area, name, or both
        if (normalized and area and normalized in _normalize_location(area)) or \
           (normalized and name and normalized in _normalize_location(name)):
            return port
    
    return None


def _enrich_port_meta_from_osm(port: Dict, bbox: Dict[str, float]) -> Dict:
    """
    Best-effort enrich port metadata from OSM.
    Adds:
      - description
      - opening_hours

    If not found, uses dummy fallback values.
    """
    port.setdefault("description", "Deskripsi tidak tersedia dari sumber OSM.")
    port.setdefault("opening_hours", "Jam buka tidak tersedia.")

    try:
        osm_ports = fetch_osm_ports(bbox=bbox, use_cache=True, limit=30)
        if not osm_ports:
            return port

        # Find nearest candidate port returned by OSM.
        def _dist(p: Dict) -> float:
            return _haversine_km(
                float(port.get("lat", 0) or 0),
                float(port.get("lng", 0) or 0),
                float(p.get("lat", 0) or 0),
                float(p.get("lng", 0) or 0),
            )

        osm_ports_sorted = sorted(osm_ports, key=_dist)
        best = osm_ports_sorted[0] if osm_ports_sorted else None

        # If lat/lng of port are missing or distance is huge, keep dummy.
        if not best:
            return port

        # Be tolerant: if port has coordinates, accept close matches.
        port_lat = port.get("lat")
        port_lng = port.get("lng")
        if port_lat is not None and port_lng is not None:
            dist_km = _haversine_km(
                float(port_lat),
                float(port_lng),
                float(best.get("lat", 0) or 0),
                float(best.get("lng", 0) or 0),
            )
            if dist_km > 0.6:
                return port

        port["description"] = best.get("description") or port.get("description")
        port["opening_hours"] = best.get("opening_hours") or port.get("opening_hours")
    except Exception as e:
        print(f"[WARN] Ferry port meta enrich error: {e}")

    return port


# ============================================
# PRIMARY LOOKUP: Exact route match
# ============================================
def find_ferry_route_exact(
    start_location: str,
    end_location: str
) -> Optional[Dict]:
    """
    Primary: Find exact ferry route match.
    Returns complete route data if found.
    Handles both old format (with "area") and Overpass format (with "name").
    """
    start_norm = _normalize_location(start_location)
    end_norm = _normalize_location(end_location)
    
    for route in FERRY_ROUTES:
        # Handle both old format (area) and Overpass format (name)
        start_port = route.get("start_port", {})
        end_port = route.get("end_port", {})
        
        route_start_area = start_port.get("area") or start_port.get("name", "")
        route_end_area = end_port.get("area") or end_port.get("name", "")
        
        route_start = _normalize_location(route_start_area)
        route_end = _normalize_location(route_end_area)
        
        # Match: "parapat → samosir" or similar
        if start_norm and end_norm and start_norm in route_start and end_norm in route_end:
            return route
    
    return None


# ============================================
# SECONDARY LOOKUP: Port-to-port fuzzy
# ============================================
def find_ferry_route_ports(
    start_port: Dict,
    end_port: Dict
) -> Optional[Dict]:
    """
    Secondary: Match ferry route using port coordinates.
    Finds closest matching route between ports.
    """
    if not start_port or not end_port:
        return None
    
    min_distance = float('inf')
    best_route = None
    
    for route in FERRY_ROUTES:
        # Distance from route's start to our start port
        dist_start = _haversine_km(
            start_port["lat"], start_port["lng"],
            route["start_port"]["lat"], route["start_port"]["lng"]
        )
        
        # Distance from route's end to our end port
        dist_end = _haversine_km(
            end_port["lat"], end_port["lng"],
            route["end_port"]["lat"], route["end_port"]["lng"]
        )
        
        total_dist = dist_start + dist_end
        
        # Consider route if both ports are reasonably close
        if dist_start < 20 and dist_end < 20 and total_dist < min_distance:
            min_distance = total_dist
            best_route = route
    
    return best_route


# ============================================
# TERTIARY LOOKUP: Closest destination + estimate
# ============================================
def find_ferry_route_estimate(
    start_lat: float,
    start_lng: float,
    end_location: str
) -> Optional[Dict]:
    """
    Tertiary: Find ferry route by closest matching end destination.
    Creates estimated route if exact match not found.
    """
    # Try to find end port
    end_port = _find_port_by_name(end_location)
    
    if not end_port:
        return None
    
    # Find closest route that ends near our destination
    closest_route = None
    min_distance = float('inf')
    
    for route in FERRY_ROUTES:
        # Distance from end port to target end
        dist_end = _haversine_km(
            end_port["lat"], end_port["lng"],
            route["end_port"]["lat"], route["end_port"]["lng"]
        )
        
        if dist_end < min_distance:
            min_distance = dist_end
            closest_route = route
    
    if closest_route and min_distance < 30:  # Max 30km deviation
        return closest_route
    
    return None


# ============================================
# FALLBACK: Generic multimodal estimate
# ============================================
def estimate_ferry_crossing(
    start_lat: float,
    start_lng: float,
    end_lat: float,
    end_lng: float,
    end_location_name: str
) -> Dict:
    """
    Fallback: Create generic ferry route estimate.
    Used when no exact route data available.
    """
    # Estimate based on distance
    distance_km = _haversine_km(start_lat, start_lng, end_lat, end_lng)
    
    # Typical ferry speeds: 25-30 km/h on Danau Toba
    duration_min = int((distance_km / 28) * 60)  # Assume 28 km/h average
    duration_min_fast = int((distance_km / 32) * 60)  # Fast: 32 km/h
    
    return {
        "id": f"estimate_{start_lat}_{start_lng}_{end_lat}_{end_lng}",
        "name": f"Ferry Route (Estimate)",
        "start_port": {
            "name": "Starting Point",
            "lat": start_lat,
            "lng": start_lng,
            "area": "Departure"
        },
        "end_port": {
            "name": f"Destination: {end_location_name}",
            "lat": end_lat,
            "lng": end_lng,
            "area": "Arrival"
        },
        "distance_km": round(distance_km, 1),
        "duration_min": duration_min,
        "duration_min_fast": duration_min_fast,
        "ferry_type": "generic_ferry",
        "capacity": 100,
        "frequency_daily": 2,
        "cost_idr": 60000,
        "environmental_score": 7.5,
        "carbon_emissions_kg": 10.0,
        "active": True,
        "is_estimate": True,
        "last_updated": "2026-05-11"
    }


# ============================================
# MAIN FALLBACK CHAIN
# ============================================
def get_ferry_route(
    start_lat: float,
    start_lng: float,
    end_lat: float,
    end_lng: float,
    start_location: str,
    end_location: str
) -> Optional[Dict]:
    """
    Get ferry route using multi-level fallback chain.
    
    Returns:
        Ferry route dict or None if not found/not suitable
    
    Fallback chain:
    1. Exact location name match
    2. Port-to-port fuzzy matching
    3. Closest destination + estimate
    4. Generic estimate (if all else fails)
    """
    
    print(f"[INFO] Ferry lookup: {start_location} -> {end_location}")
    
    # === PRIMARY: Exact match ===
    route = find_ferry_route_exact(start_location, end_location)
    if route:
        print(f"   [OK] Primary: Found exact route")
        return route
    
    # === SECONDARY: Port-to-port fuzzy ===
    start_port = _find_port_by_name(start_location)
    end_port = _find_port_by_name(end_location)
    
    if start_port and end_port:
        route = find_ferry_route_ports(start_port, end_port)
        if route:
            print(f"   [OK] Secondary: Found port-to-port match")
            return route
    
    # === TERTIARY: Closest destination + estimate ===
    route = find_ferry_route_estimate(start_lat, start_lng, end_location)
    if route:
        print(f"   [OK] Tertiary: Found closest route")
        return route
    
    # === FALLBACK: Generic estimate ===
    route = estimate_ferry_crossing(start_lat, start_lng, end_lat, end_lng, end_location)
    print(f"   [INFO] Fallback: Using generic estimate ({route['distance_km']} km)")

    # Enrich even generic ports (may still help)
    try:
        start_bbox = {"south": start_lat - 0.02, "west": start_lng - 0.03, "north": start_lat + 0.02, "east": start_lng + 0.03}
        end_bbox = {"south": end_lat - 0.02, "west": end_lng - 0.03, "north": end_lat + 0.02, "east": end_lng + 0.03}
        route["start_port"] = _enrich_port_meta_from_osm(route.get("start_port") or {}, start_bbox)
        route["end_port"] = _enrich_port_meta_from_osm(route.get("end_port") or {}, end_bbox)
    except Exception as e:
        print(f"[WARN] Ferry route port meta enrich error (fallback): {e}")

    return route


def get_ferry_routes_list() -> List[Dict]:
    """Get all available ferry routes."""
    return FERRY_ROUTES


def get_ferry_ports_list() -> List[Dict]:
    """Get all ferry ports."""
    return FERRY_PORTS
