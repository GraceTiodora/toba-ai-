from backend.services.route_service import calculate_smart_route, calculate_multimodal_route
from backend.services.ferry_route_service import get_ferry_route, get_ferry_routes_list, get_ferry_ports_list


def get_route_explanation(route_result: dict) -> str:
    """Compatibility helper for tests & simple UI explanation."""
    return _build_explanation(route_result, route_result.get("destination_name", "tujuan"))



def get_route(lat, lng, destination_name, area=None, weather=None, crowd=None, dest_coords=None):

    """
    Build routeOptions for frontend with enhanced ferry data:
    - drivingOnly: rute darat (calculate_smart_route)
    - multimodalKapal: rute kapal dengan real ferry data (get_ferry_route + calculate_multimodal)
    - ferryData: actual ferry route information (for visualization)

    Automatically determine which route is FASTEST and set as active mode.
    
    Args:
        lat, lng: Start coordinates
        destination_name: End location name
        area: Region/area
        weather, crowd: Context data
        dest_coords: Dict with "lat"/"lng" for destination (if available)
    """

    driving_only = calculate_smart_route(lat, lng, destination_name, area, weather, crowd)
    
    # === NEW: Get actual ferry route data ===
    dest_lat = dest_coords["lat"] if dest_coords else None
    dest_lng = dest_coords["lng"] if dest_coords else None
    
    ferry_route = None
    if dest_lat and dest_lng:
        ferry_route = get_ferry_route(lat, lng, dest_lat, dest_lng, area or "Departure", destination_name)
    
    # Calculate multimodal using ferry data if available
    multimodal_kapal = calculate_multimodal_route(lat, lng, destination_name, area, weather, crowd)
    
    # Enhance multimodal with real ferry data if found
    if ferry_route and not multimodal_kapal.get("error"):
        best_kapal = multimodal_kapal.get("best", {})
        if best_kapal:
            best_kapal["ferry_id"] = ferry_route.get("id")
            best_kapal["ferry_route"] = {
                "name": ferry_route.get("name"),
                "start_port": ferry_route.get("start_port"),
                "end_port": ferry_route.get("end_port"),
                "duration_min": ferry_route.get("duration_min"),
                "duration_min_fast": ferry_route.get("duration_min_fast"),
                "cost_idr": ferry_route.get("cost_idr"),
                "environmental_score": ferry_route.get("environmental_score"),
                "carbon_emissions_kg": ferry_route.get("carbon_emissions_kg"),
                "ferry_type": ferry_route.get("ferry_type"),
                "capacity": ferry_route.get("capacity"),
                "frequency_daily": ferry_route.get("frequency_daily"),
            }

    if driving_only.get("error") and multimodal_kapal.get("error"):
        return {
            "error": driving_only["error"] or multimodal_kapal["error"],
            "explanation": "❌ Gagal membuat rute.",
        }

    # Determine which route is fastest
    fastest_mode = _get_fastest_mode(driving_only, multimodal_kapal)
    active = driving_only if fastest_mode == "driving" else multimodal_kapal
    
    explanation = _build_explanation(active, destination_name, fastest_mode) if active else ""

    # Keep legacy keys `best/path` for MapView fallback (driving)
    # so existing UI doesn't break.
    legacy_best = driving_only.get("best") or {}

    return {
        "mode": fastest_mode,
        "fastestMode": fastest_mode,
        "explanation": explanation,
        # new structure for 2-options UI
        "routeOptions": {
            "drivingOnly": driving_only,
            "multimodalKapal": multimodal_kapal,
        },
        # NEW: Ferry data for decision scoring & visualization
        "ferryRoute": ferry_route,
        # legacy compatibility (darat)
        "best": legacy_best,
        "path": legacy_best.get("path") if isinstance(legacy_best, dict) else None,
        "segments": driving_only.get("segments") or None,
    }




def _get_fastest_mode(driving_only, multimodal_kapal):
    """
    Compare driving and multimodal routes to determine which is fastest.
    Returns: "driving" or "kapal"
    """
    # Get duration from best routes
    driving_duration = None
    kapal_duration = None
    
    if not driving_only.get("error"):
        best_driving = driving_only.get("best", {})
        driving_duration = best_driving.get("duration_min")
    
    if not multimodal_kapal.get("error"):
        best_kapal = multimodal_kapal.get("best", {})
        kapal_duration = best_kapal.get("duration_min")
    
    # If both are available, compare and return fastest
    if driving_duration is not None and kapal_duration is not None:
        return "kapal" if kapal_duration < driving_duration else "driving"
    
    # If only one is available, return that one
    if kapal_duration is not None:
        return "kapal"
    if driving_duration is not None:
        return "driving"
    
    # Fallback
    return "driving"


def _build_explanation(result, destination_name, fastest_mode=None):
    """Build natural language explanation for the route."""
    return _build_road_explanation(result, destination_name, fastest_mode)


def _build_road_explanation(result, destination_name, fastest_mode=None):
    """Build explanation for route with fastest mode indicator."""
    best = result.get("best", {})
    
    if not best:
        return f"Rute ke {destination_name} tidak dapat dihitung."
    
    mode_type = best.get("mode", "driving")
    is_fastest = (fastest_mode == "kapal" and mode_type == "multimodal") or \
                 (fastest_mode == "driving" and mode_type == "driving")
    
    fastest_badge = "⚡ TERCEPAT" if is_fastest else ""
    
    lines = [
        f"🛣️ **Rute ke {destination_name}** {fastest_badge}",
        "",
    ]
    
    if mode_type == "multimodal":
        lines.extend([
            f"📍 Total jarak: {best.get('total_distance_km', 0)} km",
            f"⏱️ Estimasi waktu: {best.get('total_duration_min', 0)} menit",
            "",
            "🚗 **Segmen:**",
            f"   1. Mobil ke pelabuhan (darat)",
            f"   2. Kapal (estimasi ~{best.get('water_duration_min', 0)} menit)",
            f"   3. Mobil dari pelabuhan",
        ])
    else:
        lines.extend([
            f"📍 Jarak: {best.get('distance_km', 0)} km",
            f"⏱️ Estimasi waktu: {best.get('duration_min', 0)} menit",
        ])
    
    labels = best.get("labels", [])
    if labels:
        lines.append(f"🏷️ Label: {', '.join(labels)}")
    
    # Add alternatives info
    alternatives = result.get("alternatives", [])
    if len(alternatives) > 1:
        lines.append("")
        lines.append("📋 **Alternatif rute:**")
        for i, alt in enumerate(alternatives[1:3], 2):
            lines.append(
                f"   {i}. {alt.get('distance_km', 0)} km, "
                f"{alt.get('duration_min', 0)} menit "
                f"(score: {alt.get('score', 0)})"
            )
    
    return "\n".join(lines)



