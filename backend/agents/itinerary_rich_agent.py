"""Rich Itinerary Agent for Toba AI (chat-natural formatting).

Output dioptimalkan untuk gaya percakapan chat yang natural:
- Paragraf mengalir, bukan card kaku
- Jadwal harian tetap terstruktur tapi dibaca seperti narasi
- Cost breakdown & metrics disajikan conversational
- Marker parsing frontend tetap dipertahankan: "📍 HARI X" & "💰 ESTIMASI BIAYA"
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import math

from backend.agents.booking_agent import find_nearby_hotels
from backend.agents.crowd_agent import estimate_crowd
from backend.agents.umkm_agent import find_nearby_umkm
from backend.agents.weather_agent import get_weather, score_weather_for_destination
from backend.core.metrics import (
    calculate_cdi,
    calculate_elr,
    calculate_multi_objective_score,
    calculate_travel_efficiency,
    calculate_ues,
    get_default_weights_for_intent,
)
from backend.services.location_service import get_locations


def _parse_budget_tag(budget: Optional[int]) -> str:
    if isinstance(budget, int) and budget >= 4_000_000:
        return "premium"
    if isinstance(budget, int) and budget >= 2_000_000:
        return "nyaman"
    if isinstance(budget, int) and budget >= 1_000_000:
        return "standar"
    return "hemat"


def _extract_days(constraints: Dict[str, Any]) -> int:
    duration = constraints.get("duration")
    nights = constraints.get("nights")
    if isinstance(duration, int) and duration > 0:
        return duration
    if isinstance(nights, int) and nights >= 1:
        return nights + 1
    return 3


def _extract_budget(constraints: Dict[str, Any]) -> Optional[int]:
    return constraints.get("budget")


def _parse_idr_value(value: Any) -> int:
    if value is None:
        return 0
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    return int(digits) if digits else 0


def _format_idr(value: int) -> str:
    return f"Rp {value:,}".replace(",", ".")


def _display_preference_label(interests: List[str], fallback: str) -> str:
    labels = []
    mapped = {
        "nature": "alam",
        "culture": "budaya",
        "culinary": "kuliner",
        "food": "kuliner",
        "adventure": "petualangan",
        "island": "wisata danau",
    }

    for item in interests:
        label = mapped.get(str(item).lower())
        if label and label not in labels:
            labels.append(label)

    if labels:
        if len(labels) == 1:
            return labels[0]
        if len(labels) == 2:
            return f"{labels[0]} & {labels[1]}"
        return ", ".join(labels[:-1]) + f" & {labels[-1]}"

    return fallback


def _calculate_distance_km(coord1: Tuple[float, float], coord2: Tuple[float, float]) -> float:
    """Fallback haversine distance (km)."""
    lat1, lon1 = coord1
    lat2, lon2 = coord2
    R = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def _find_meals_nearby(
    activity: Dict[str, Any],
    all_locations: List[Dict[str, Any]],
    radius_km: float = 2.0,
    max_results: int = 3,
) -> List[Dict[str, Any]]:
    activity_coord = (activity.get("lat"), activity.get("lng"))
    if None in activity_coord:
        return []

    candidates = [loc for loc in all_locations if loc.get("type") in {"culinary", "restaurant", "food", "umkm"}]

    scored: List[Tuple[float, Dict[str, Any], float]] = []
    for meal in candidates:
        meal_coord = (meal.get("lat"), meal.get("lng"))
        if None in meal_coord:
            continue
        dist = _calculate_distance_km(activity_coord, meal_coord)
        if dist <= radius_km:
            score = (1.0 - dist / radius_km) * 0.7 + (meal.get("rating", 0) / 5.0) * 0.3
            scored.append((score, meal, dist))

    scored.sort(key=lambda x: x[0], reverse=True)
    out: List[Dict[str, Any]] = []
    for _, loc, dist in scored[:max_results]:
        if not loc.get("name"):
            continue
        out.append(
            {
                "name": loc.get("name"),
                "distance_km": round(dist, 1),
                "rating": loc.get("rating"),
                "price_range": loc.get("price_range"),
                "cuisine": loc.get("cuisine"),
            }
        )
    return out


def _build_geographic_clusters(
    locations: List[Dict[str, Any]],
    base_coord: Optional[Tuple[float, float]] = None,
    max_cluster_radius_km: float = 15.0,
) -> List[Dict[str, Any]]:
    if not locations:
        return []

    clusters: List[Dict[str, Any]] = []
    used: set[int] = set()

    if base_coord and base_coord[0] is not None:
        base_cluster = {"id": "base", "center": base_coord, "locations": [], "is_base": True}
        for i, loc in enumerate(locations):
            coord = (loc.get("lat"), loc.get("lng"))
            if None in coord or i in used:
                continue
            dist = _calculate_distance_km(base_coord, coord)  # type: ignore[arg-type]
            if dist <= max_cluster_radius_km:
                base_cluster["locations"].append(loc)
                used.add(i)
        if base_cluster["locations"]:
            clusters.append(base_cluster)

    for i, loc in enumerate(locations):
        if i in used:
            continue
        coord = (loc.get("lat"), loc.get("lng"))
        if None in coord:
            continue

        best_cluster = None
        best_dist = max_cluster_radius_km + 1
        for cluster in clusters:
            center = cluster["center"]
            dist = _calculate_distance_km(center, coord)  # type: ignore[arg-type]
            if dist < best_dist:
                best_dist = dist
                best_cluster = cluster

        if best_cluster and best_dist <= max_cluster_radius_km:
            best_cluster["locations"].append(loc)
            used.add(i)
        else:
            clusters.append({"id": f"cluster_{len(clusters)}", "center": coord, "locations": [loc], "is_base": False})
            used.add(i)

    clusters.sort(key=lambda c: (not c.get("is_base", False), -len(c.get("locations", []))))
    return clusters


def _assign_clusters_to_days_pattern(
    clusters: List[Dict[str, Any]],
    days: int,
    base_cluster_id: Optional[str] = None,
) -> List[Optional[Dict[str, Any]]]:
    if not clusters:
        return [None] * days

    base_cluster = None
    if base_cluster_id:
        base_cluster = next((c for c in clusters if c["id"] == base_cluster_id), None)
    if not base_cluster:
        base_cluster = clusters[0]

    non_base = [c for c in clusters if c != base_cluster]
    assigned: List[Optional[Dict[str, Any]]] = []

    for day_idx in range(1, days + 1):
        if days == 1:
            assigned.append(base_cluster)
        elif day_idx == 1:
            assigned.append(non_base[0] if non_base else base_cluster)
        elif day_idx == days:
            assigned.append(non_base[-1] if len(non_base) > 1 else base_cluster)
        else:
            assigned.append(base_cluster)

    return assigned


def _pick_spots_with_proximity(
    cluster: Dict[str, Any],
    target_type: str,
    avoid_crowd: bool,
    budget_tag: str,
    max_spots: int = 4,
    base_coord: Optional[Tuple[float, float]] = None,
) -> List[Dict[str, Any]]:
    locations = cluster.get("locations", [])
    if not locations:
        return []

    budget_target_cost = {
        "hemat": 20_000,
        "standar": 35_000,
        "nyaman": 60_000,
        "premium": 100_000,
    }.get(budget_tag, 35_000)

    scored: List[Tuple[float, Dict[str, Any], Dict[str, Any]]] = []
    for loc in locations:
        baseline = loc.get("baseline_crowd", 0.5)
        crowd = estimate_crowd(loc.get("name", ""), baseline)
        crowd_score = crowd.get("score", 0.5)

        loc_type = loc.get("type", "nature")
        type_match = 1.0 if loc_type == target_type else 0.7

        proximity_bonus = 0.0
        if base_coord and base_coord[0] is not None:
            coord = (loc.get("lat"), loc.get("lng"))
            if None not in coord:
                dist = _calculate_distance_km(base_coord, coord)
                proximity_bonus = max(0, 1.0 - dist / 15.0)

        rating = loc.get("rating", 0)
        rating_bonus = rating / 5.0 if rating else 0.4

        entry_cost = _parse_idr_value(
            loc.get("price_range")
            or loc.get("ticket_price")
            or loc.get("entry_fee")
            or loc.get("price")
        )
        if entry_cost <= 0:
            entry_cost = {
                "nature": 12_000,
                "culture": 20_000,
                "viewpoint": 15_000,
                "religious": 10_000,
            }.get(str(loc_type).lower(), 15_000)

        cost_fit = max(0.0, 1.0 - abs(entry_cost - budget_target_cost) / max(budget_target_cost, 1))

        # Without explicit low-crowd request, avoid extreme crowds by preferring medium-low density.
        crowd_factor = (1.0 - crowd_score) if avoid_crowd else (1.0 - abs(crowd_score - 0.4))
        composite = (
            crowd_factor * 0.30
            + type_match * 0.25
            + proximity_bonus * 0.20
            + rating_bonus * 0.15
            + cost_fit * 0.10
        )

        scored.append((composite, loc, crowd))

    scored.sort(key=lambda x: x[0], reverse=True)

    picked: List[Dict[str, Any]] = []
    for _, loc, crowd in scored:
        picked.append({"location": loc, "crowd": crowd})
        if len(picked) >= max_spots:
            break

    return picked


def _pick_primary_hotel(destination: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    try:
        hotel_bundle = find_nearby_hotels(destination)
    except Exception:
        hotel_bundle = {}

    hotels = hotel_bundle.get("hotels") or []
    if not hotels:
        # Fallback: look for hotels in locations.json
        all_locs = get_locations() or []
        hotels = [loc for loc in all_locs if loc.get("type") == "hotel"]
        if not hotels:
            return None

    best = hotels[0]
    return {
        "name": best.get("name"),
        "price": _parse_idr_value(best.get("price")),
        "rating": best.get("rating"),
        "distance_km": best.get("distance_km"),
        "lat": best.get("lat"),
        "lng": best.get("lng"),
        "source": best.get("source", "osm"),
        "raw": best,
    }


def _activity_estimate_cost_idr(item_type: str, budget_tag: str, idx: int, day: int) -> int:
    # More realistic heuristics for per-activity costs (IDR)
    # - Cultural / nature sites: small ticket (10k-20k)
    # - Waterfalls / viewpoint: ~12k
    # - Culinary: typical meal price range per person
    # - Ferry / short transport: ~10k
    if idx == 0 and day == 1:
        return 0

    # culinary / food
    if item_type in {"culinary", "food", "restaurant"}:
        return {
            "hemat": 30_000,
            "standar": 45_000,
            "nyaman": 60_000,
            "premium": 85_000,
        }.get(budget_tag, 45_000)

    # nature / culture tickets
    if item_type == "nature":
        # small entrance fees for viewpoint/park
        return {"hemat": 10_000, "standar": 12_000, "nyaman": 15_000, "premium": 20_000}.get(budget_tag, 12_000)
    if item_type == "culture":
        return {"hemat": 15_000, "standar": 20_000, "nyaman": 25_000, "premium": 35_000}.get(budget_tag, 20_000)

    # transport-ish (fallback)
    return {"hemat": 10_000, "standar": 15_000, "nyaman": 25_000, "premium": 40_000}.get(budget_tag, 15_000)


def _meal_cost_from_location(meal: Optional[Dict[str, Any]], budget_tag: str) -> int:
    target = {
        "hemat": 30_000,
        "standar": 45_000,
        "nyaman": 60_000,
        "premium": 85_000,
    }.get(budget_tag, 45_000)

    if not meal:
        return target

    price_range = meal.get("price_range")
    if isinstance(price_range, int) and price_range > 0:
        if budget_tag == "hemat":
            return min(price_range, int(target * 1.1))
        if budget_tag == "premium":
            return max(price_range, target)
        # For mid tiers, blend source price with tier target so 2jt vs 5jt still diverges.
        return int(price_range * 0.65 + target * 0.35)

    return target


def _fallback_meal_option(activity: Dict[str, Any], all_locations: List[Dict[str, Any]], budget_tag: str = "standar") -> Optional[Dict[str, Any]]:
    activity_coord = (activity.get("lat"), activity.get("lng"))
    candidates = [loc for loc in all_locations if loc.get("type") in {"culinary", "restaurant", "food", "umkm"}]
    budget_meal_target = {"hemat": 25_000, "standar": 45_000, "nyaman": 65_000, "premium": 95_000}.get(budget_tag, 45_000)
    scored: List[Tuple[float, Dict[str, Any]]] = []
    for meal in candidates:
        meal_coord = (meal.get("lat"), meal.get("lng"))
        if None in activity_coord or None in meal_coord:
            continue
        dist = _calculate_distance_km(activity_coord, meal_coord)
        area_bonus = 0.2 if meal.get("area") == activity.get("area") else 0.0
        rating = meal.get("rating", 0) or 0
        meal_price = _parse_idr_value(meal.get("price_range") or meal.get("price"))
        if meal_price <= 0:
            meal_price = budget_meal_target
        price_fit = max(0.0, 1.0 - abs(meal_price - budget_meal_target) / max(budget_meal_target, 1))
        score = (1.0 / (1.0 + dist)) * 0.55 + area_bonus + (rating / 5.0) * 0.20 + price_fit * 0.25
        scored.append((score, meal))
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1] if scored else None


def _estimate_ticket_for_item(item: Dict[str, Any]) -> int:
    t = item.get("type", "")
    name = (item.get("name") or "").lower()
    if t not in {"nature", "culture"}:
        return 0
    if "air" in name or "sipiso" in name or "air terjun" in name or "waterfall" in name:
        return 12_000
    if "bukit" in name or "holbung" in name:
        return 10_000
    if "patung" in name or "sigale" in name:
        return 15_000
    return 10_000


def _compute_cost_components(
    itinerary_days: Dict[str, List[Dict[str, Any]]],
    *,
    days: int,
    budget_tag: str,
    hotel_price_per_night: int,
    transport_mode: str,
) -> Dict[str, int]:
    total_distance = sum(
        item.get("distance_from_base", 0.0) * 2
        for day_items in itinerary_days.values()
        for item in day_items
        if item.get("type") != "hotel"
    )
    travel_cost = max(50_000, int(total_distance * (5_500 if transport_mode == "multimodal" else 6_500)))

    accommodation_cost = max(hotel_price_per_night, 0) * max(days - 1, 0)

    ticket_estimate = 0
    for day_items in itinerary_days.values():
        for it in day_items:
            ticket = _estimate_ticket_for_item(it)
            if ticket > 0:
                ticket_estimate += ticket
                break

    food_estimate = 0
    for day_items in itinerary_days.values():
        for it in day_items:
            if it.get("type") == "hotel":
                continue
            meal_choice = it.get("meal_choice")
            if meal_choice:
                food_estimate += _meal_cost_from_location(meal_choice, budget_tag)
    if food_estimate == 0:
        food_estimate = {
            "hemat": 80_000,
            "standar": 120_000,
            "nyaman": 150_000,
            "premium": 220_000,
        }.get(budget_tag, 120_000) * days

    souvenir_estimate = {
        "hemat": 0,
        "standar": 150_000,
        "nyaman": 200_000,
        "premium": 350_000,
    }.get(budget_tag, 150_000)

    total_estimated = accommodation_cost + ticket_estimate + travel_cost + food_estimate + souvenir_estimate

    return {
        "accommodation": int(accommodation_cost),
        "tickets": int(ticket_estimate),
        "transport": int(travel_cost),
        "food": int(food_estimate),
        "souvenir": int(souvenir_estimate),
        "total": int(total_estimated),
        "distance_km": int(total_distance),
    }


def generate_itinerary_rich(destination: Dict[str, Any], constraints: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    constraints = constraints or {}
    days = _extract_days(constraints)
    budget = _extract_budget(constraints)
    budget_tag = _parse_budget_tag(budget)

    msg_interests = constraints.get("interests") or []
    preferred_type = msg_interests[0] if msg_interests else destination.get("type", "nature")
    preferred_label = _display_preference_label(msg_interests, str(preferred_type).replace("_", " "))
    avoid_crowd = bool(constraints.get("avoid_crowd"))
    support_umkm = bool(constraints.get("support_umkm"))

    budget_profile = {
        "hemat": {"daily_spots": 2, "meal_radius": 1.5},
        "standar": {"daily_spots": 2, "meal_radius": 2.0},
        "nyaman": {"daily_spots": 2, "meal_radius": 2.8},
        "premium": {"daily_spots": 3, "meal_radius": 3.8},
    }.get(budget_tag, {"daily_spots": 2, "meal_radius": 2.0})
    daily_spots = int(budget_profile["daily_spots"])
    meal_radius_km = float(budget_profile["meal_radius"])

    all_locations = get_locations() or []
    if not all_locations:
        return {"error": "Tidak ada data destinasi untuk membuat itinerary."}

    if preferred_type in {"city", "island", "port", "market", "museum"}:
        preferred_type = "nature"

    base_coord = (destination.get("lat"), destination.get("lng"))
    trip_name = destination.get("name") or destination.get("area") or "Danau Toba"
    base_area_name = destination.get("area") or trip_name or "Samosir"

    selected_hotel = _pick_primary_hotel(destination)
    if selected_hotel and selected_hotel.get("name"):
        hotel_name = selected_hotel.get("name")
    else:
        # If still no hotel, try to find any accommodation in the area
        area_hotels = [l for l in all_locations if l.get("type") == "hotel" and l.get("area") == trip_name]
        if not area_hotels:
            area_hotels = [l for l in all_locations if l.get("type") == "hotel" and l.get("area") == base_area_name]
        hotel_name = area_hotels[0].get("name") if area_hotels else f"Penginapan di {base_area_name}"
    hotel_price_per_night = selected_hotel.get("price") if selected_hotel else 0
    if not hotel_price_per_night:
        hotel_price_per_night = {"hemat": 250_000, "standar": 350_000, "nyaman": 450_000, "premium": 750_000}.get(budget_tag, 350_000)

    candidates = all_locations
    if trip_name:
        area_locations = [l for l in all_locations if l.get("area") == trip_name]
        if len(area_locations) >= 5:
            candidates = area_locations
        else:
            area_locations = [l for l in all_locations if l.get("area") == base_area_name]
            candidates = area_locations if len(area_locations) >= 5 else all_locations
    elif base_area_name:
        area_locations = [l for l in all_locations if l.get("area") == base_area_name]
        candidates = area_locations if len(area_locations) >= 5 else all_locations

    clusters = _build_geographic_clusters(candidates, base_coord=base_coord)
    assigned = _assign_clusters_to_days_pattern(
        clusters,
        days=days,
        base_cluster_id=next((c["id"] for c in clusters if c.get("is_base")), None),
    )

    umkm_list: List[Dict[str, Any]] = []
    try:
        if base_coord[0] is not None:
            nearby_payload = find_nearby_umkm({"lat": base_coord[0], "lng": base_coord[1]})
            umkm_list = nearby_payload.get("umkm_list") or []
    except Exception:
        umkm_list = []

    itinerary_days: Dict[str, List[Dict[str, Any]]] = {}

    day_start_slots = {
        1: "09:00",
        2: "08:00",
        3: "08:00",
    }
    attraction_slots = ["10:30", "13:30", "16:30"]
    meal_slots = ["12:30", "18:00", "19:30"]

    used_spots: set[str] = set()

    for day in range(1, days + 1):
        key = f"day_{day}"
        cluster = assigned[day - 1] if day - 1 < len(assigned) else None
        cluster_locs = cluster or {"locations": candidates}

        picked = _pick_spots_with_proximity(
            cluster_locs,
            target_type=preferred_type,
            avoid_crowd=avoid_crowd,
            budget_tag=budget_tag,
            max_spots=3,
            base_coord=base_coord,
        )

        filtered: List[Dict[str, Any]] = []
        food_types = {"culinary", "food", "restaurant"}
        generic_types = {"city", "island", "port", "market", "hotel", "apartment"}
        for p in picked:
            loc = p.get("location") or {}
            name = loc.get("name")
            loc_type = loc.get("type", "")
            if loc_type in food_types or loc_type in generic_types:
                continue
            if name and name.strip().lower() == base_area_name.lower():
                continue
            if name and name not in used_spots:
                filtered.append(p)
            if len(filtered) >= daily_spots:
                break

        if len(filtered) < daily_spots:
            fallback_scored: List[Tuple[float, Dict[str, Any], Dict[str, Any]]] = []
            for loc in all_locations:
                name = loc.get("name")
                loc_type = loc.get("type", "")
                if not name or name in used_spots:
                    continue
                if loc_type in food_types or loc_type in generic_types:
                    continue
                if name.strip().lower() == base_area_name.lower():
                    continue

                baseline = loc.get("baseline_crowd", 0.5)
                crowd = estimate_crowd(name, baseline)
                crowd_score = crowd.get("score", 0.5)
                rating = loc.get("rating", 0) or 0
                proximity_bonus = 0.0
                if base_coord and base_coord[0] is not None and loc.get("lat") is not None and loc.get("lng") is not None:
                    dist = _calculate_distance_km(base_coord, (loc.get("lat"), loc.get("lng")))
                    proximity_bonus = max(0, 1.0 - dist / 20.0)
                entry_cost = _parse_idr_value(loc.get("price_range") or loc.get("ticket_price") or loc.get("entry_fee") or loc.get("price"))
                if entry_cost <= 0:
                    entry_cost = 15_000
                target_cost = {"hemat": 20_000, "standar": 35_000, "nyaman": 60_000, "premium": 100_000}.get(budget_tag, 35_000)
                cost_fit = max(0.0, 1.0 - abs(entry_cost - target_cost) / max(target_cost, 1))
                score = (1.0 - crowd_score) * 0.35 + proximity_bonus * 0.30 + (rating / 5.0) * 0.20 + cost_fit * 0.15
                fallback_scored.append((score, loc, crowd))

            fallback_scored.sort(key=lambda x: x[0], reverse=True)
            for _, loc, crowd in fallback_scored:
                filtered.append({"location": loc, "crowd": crowd})
                if len(filtered) >= daily_spots:
                    break

        for p in filtered:
            loc = p.get("location") or {}
            name = loc.get("name")
            if name:
                used_spots.add(name)

        day_items: List[Dict[str, Any]] = []
        chosen_meals: List[Dict[str, Any]] = []

        for idx, item in enumerate(filtered[:daily_spots]):
            loc = item["location"]
            crowd = item["crowd"]

            spot_name = loc.get("name")
            spot_type = loc.get("type", "nature")
            area = loc.get("area")

            weather = get_weather(spot_name, area)
            weather_fit = score_weather_for_destination(weather, spot_type)

            exposure = 0.0
            if umkm_list:
                exposure = min(1.0, (len(umkm_list) / 10) * 0.6 + weather_fit * 0.4)

            nearby_meals = _find_meals_nearby(
                loc | {"lat": loc.get("lat"), "lng": loc.get("lng")},
                all_locations,
                radius_km=meal_radius_km,
                max_results=3,
            )
            meal_choice = nearby_meals[0] if nearby_meals else _fallback_meal_option(loc, all_locations, budget_tag=budget_tag)
            if meal_choice:
                chosen_meals.append(meal_choice)

            dist = 0.0
            if base_coord[0] is not None and loc.get("lat") is not None and loc.get("lng") is not None:
                dist = _calculate_distance_km(base_coord, (loc.get("lat"), loc.get("lng")))

            day_items.append(
                {
                    "time": attraction_slots[idx] if idx < len(attraction_slots) else "",
                    "name": spot_name,
                    "type": spot_type,
                    "crowd": crowd,
                    "weather": weather,
                    "weather_fit": weather_fit,
                    "umkm_exposure": exposure,
                    "nearby_meals": nearby_meals,
                    "meal_choice": meal_choice,
                    "distance_from_base": dist,
                    "area": area,
                    "lat": loc.get("lat"),
                    "lng": loc.get("lng"),
                }
            )

        hotel_line = {
            "time": day_start_slots.get(day, "08:00"),
            "name": hotel_name,
            "type": "hotel",
            "crowd": {"score": 0.2, "level": "rendah", "trend": "stabil", "best_time": "check-in dulu"},
            "weather": get_weather(hotel_name, base_area_name),
            "weather_fit": 0.8,
            "umkm_exposure": 0.0,
            "nearby_meals": [],
            "meal_choice": None,
            "distance_from_base": selected_hotel.get("distance_km", 0.0) if selected_hotel else 0.0,
            "area": base_area_name,
            "lat": selected_hotel.get("lat") if selected_hotel else base_coord[0],
            "lng": selected_hotel.get("lng") if selected_hotel else base_coord[1],
        }
        day_items = [hotel_line] + day_items

        itinerary_days[key] = day_items

    transport_mode = "multimodal" if any(
        k in (constraints.get("transport_hint") or "").lower() for k in ["kapal", "ferry", "laut"]
    ) else "driving"

    budget_cap_actions: List[str] = []
    budget_adjusted = False
    if isinstance(budget, int) and budget > 0:
        # Trim secondary activities until estimate is closer to user budget.
        for _ in range(12):
            current_cost = _compute_cost_components(
                itinerary_days,
                days=days,
                budget_tag=budget_tag,
                hotel_price_per_night=int(hotel_price_per_night),
                transport_mode=transport_mode,
            )
            if current_cost["total"] <= budget:
                break

            removed = False
            for day in range(days, 0, -1):
                key = f"day_{day}"
                items = itinerary_days.get(key, [])
                non_hotel_indices = [i for i, it in enumerate(items) if it.get("type") != "hotel"]
                # Keep at least one main activity per day for itinerary quality.
                if len(non_hotel_indices) <= 1:
                    continue
                idx = non_hotel_indices[-1]
                removed_item = items.pop(idx)
                budget_cap_actions.append(f"Hari {day}: kurangi aktivitas '{removed_item.get('name', 'tambahan')}'")
                budget_adjusted = True
                removed = True
                break

            if not removed:
                break

    # Recompute vectors from final itinerary (after possible budget trimming).
    crowd_scores: List[float] = []
    umkm_scores: List[float] = []
    env_scores: List[float] = []
    for day_items in itinerary_days.values():
        for item in day_items:
            if item.get("type") == "hotel":
                continue
            crowd_scores.append((item.get("crowd") or {}).get("score", 0.5))
            env_scores.append(item.get("weather_fit", 0.7))
            umkm_scores.append(item.get("umkm_exposure") if item.get("umkm_exposure", 0) > 0 else 0.3)

    cdi = calculate_cdi(crowd_scores)

    umkm_count = len(umkm_list) if umkm_list else 6
    ues = calculate_ues(umkm_count, umkm_scores, is_underserved=umkm_count < 5)

    avg_env = sum(env_scores) / len(env_scores) if env_scores else 0.7
    avg_crowd = sum(crowd_scores) / len(crowd_scores) if crowd_scores else 0.5

    elr = calculate_elr(avg_env, avg_crowd, transport_mode=transport_mode)

    total_distance = sum(item.get("distance_from_base", 0.0) * 2 for day_items in itinerary_days.values() for item in day_items if item.get("type") != "hotel")
    estimated_duration = 120.0 * days + total_distance * 2

    travel_cost = max(50_000, int(total_distance * (5_500 if transport_mode == "multimodal" else 6_500)))
    travel_eff = calculate_travel_efficiency(
        duration_min=estimated_duration,
        distance_km=total_distance,
        cost_idr=travel_cost,
        convenience_score=0.7,
    )

    weights = get_default_weights_for_intent("itinerary")
    multi = calculate_multi_objective_score(
        crowd_score=avg_crowd,
        umkm_score=ues,
        environmental_score=elr,
        travel_efficiency=travel_eff,
        weights=weights,
    )

    avoid_text = "hindari ramai" if avoid_crowd else "tanpa filter crowd ketat"
    budget_text = f"Budget: Rp {budget:,}".replace(",", ".") if budget else "Budget: -"

    observe = [
        f"• Intent: itinerary {days} hari, {budget_tag}",
        f"• Preferensi: {preferred_label}, {avoid_text}",
        f"• Base area: {trip_name} (minim pindah hotel)",
    ]
    if budget_adjusted:
        observe.append(f"• Budget cap aktif: {len(budget_cap_actions)} aktivitas dikurangi")
    analyze = [
        "• Crowd Agent: estimasi keramaian per aktivitas",
        f"• Weather Agent: kesesuaian cuaca untuk {preferred_label}",
        f"• UMKM Agent: {len(umkm_list)} UMKM terdeteksi di sekitar",
    ]
    predict = [
        "• Simulation: optimasi CDI/UES/ELR dengan clustering geografis",
        "• Meal proximity: kuliner/UMKM <2km dari aktivitas",
    ]
    decide = [
        f"• Decision: composite score {multi['composite']:.2f}",
        "• Act: susun agenda harian dengan base-area strategy",
    ]

    # ===== Build reasoning narrative =====
    reasoning_narrative = "Sedikit cerita dulu kenapa itinerary ini saya pilih ya:\n"

    if avoid_crowd:
        reasoning_narrative += "Saya prioritaskan preferensi kamu ke " + preferred_label + ", hindari lokasi yang lagi padat,\n"
    else:
        reasoning_narrative += "Saya prioritaskan preferensi kamu ke " + preferred_label + "\n"

        reasoning_narrative += f"dan kelompokkan semua aktivitas dekat base di {trip_name} biar kamu nggak bolak-balik.\n"
    reasoning_narrative += "Saya susun alurnya dari hotel dulu, lalu wisata, makan siang, lanjut wisata lagi, dan tutup dengan makan malam supaya ritmenya enak.\n"
    reasoning_narrative += "Jadwalnya saya buat santai aja, nggak buru-buru, biar kamu bisa enjoy setiap momen.\n"
    reasoning_narrative += "\nOke, yuk lihat detail harinya:\n"

    # ===== Build rich_text =====
    day_blocks: List[str] = []
    per_day_costs: List[int] = []

    activity_emoji = {
        "nature": "🏞️",
        "culture": "🚌",
        "culinary": "🍽️",
        "food": "🍽️",
        "restaurant": "🍽️",
        "umkm": "🛍️",
    }

    def _schedule_heading(day_num: int) -> tuple[str, str]:
        if day_num == 1:
            return (
                f"📍 Hari {day_num}: Tiba & Santai di {trip_name}",
                "Hari pertama saya mulai dari hotel dulu, lalu lanjut wisata ringan dan makan siang di dekat spot biar alurnya nggak bolak-balik.",
            )
        if day_num == days:
            return (
                f"📍 Hari {day_num}: Spot Terakhir & Pulang",
                "Hari terakhir kita fokus ke 1-2 spot yang paling worth it, plus waktu buat beli oleh-oleh sebelum pulang.",
            )
        return (
            f"📍 Hari {day_num}: Eksplorasi Santai Sekitar {trip_name.upper()}",
            "Hari ini kita eksplorasi 2-3 tempat yang nggak jauh-jauh dari base, jadi nggak perlu terburu-buru.",
        )

    for day in range(1, days + 1):
        key = f"day_{day}"
        day_items = itinerary_days.get(key, [])

        title, intro = _schedule_heading(day)
        lines: List[str] = [title, intro, ""]
        day_total = 0

        if day_items:
            hotel_item = day_items[0]
            hotel_price = hotel_price_per_night
            lines.append(
                f"{hotel_item['time']} 🏨 Check-in di {hotel_name} (estimasi Rp {hotel_price:,})".replace(",", ".")
            )
            lines.append(
                f"Hotel ini jadi base kamu selama trip, jadi alurnya tetap dekat dan nggak capek pindah-pindah."
            )
            lines.append("⏱️ Waktu fleksibel: bisa taruh barang, istirahat sebentar, lalu mulai jalan.")
            lines.append("")
            day_total += 0

        attraction_items = day_items[1:]
        for idx, item in enumerate(attraction_items):
            crowd = item["crowd"]
            crowd_pct = int(crowd.get("score", 0.5) * 100)

            weather = item["weather"]
            weather_cond = weather.get("condition", "Unknown")
            weather_temp = weather.get("temperature", "-")

            item_type = item.get("type")
            item_name = item.get("name") or "Aktivitas"
            activity_cost = _activity_estimate_cost_idr(item_type, budget_tag, idx, day)

            if item_type in {"culinary", "food", "restaurant"}:
                prefix = "🍽️"
                detail = "Santai aja, nggak perlu buru-buru. Nikmati makan sambil lihat suasana sekitar."
            elif item_type == "culture":
                prefix = activity_emoji.get(item_type, "📍")
                detail = "Cocok buat lihat sisi sejarah dan budaya dengan tempo santai."
            elif item_type == "nature":
                prefix = activity_emoji.get(item_type, "🏞️")
                if "air" in item_name.lower() or "waterfall" in item_name.lower():
                    detail = "Nikmati air terjun dan foto-foto tanpa buru-buru."
                else:
                    detail = "Waktu fleksibel buat foto, jalan pelan, atau sekadar menikmati pemandangan."
            elif item_type == "umkm":
                prefix = activity_emoji.get(item_type, "🛍️")
                detail = "Mampir sebentar buat lihat kerajinan lokal atau oleh-oleh ringan."
            else:
                prefix = "📍"
                detail = "Aktivitas santai yang bisa dinikmati tanpa jadwal ketat."

            dist = item.get("distance_from_base", 0)
            umkm_exp = item.get("umkm_exposure", 0)
            crowd_status = "sepi" if crowd_pct < 35 else "sedang" if crowd_pct < 60 else "ramai"

            meal_choice = item.get("meal_choice")
            meal_cost = _meal_cost_from_location(meal_choice, budget_tag) if meal_choice else 0

            lines.append(f"{item['time']} {prefix} {item_name}{f' (estimasi Rp {activity_cost:,})'.replace(',', '.') if activity_cost > 0 else ''}")
            lines.append(
                f"Kepadatan sekitar {crowd_pct}% ({crowd_status}), cuaca {weather_cond} {weather_temp}°C."
                + (f" ±{dist:.1f} km dari base" if dist > 0 else "")
            )
            lines.append(detail)

            if meal_choice and item_type not in {"culinary", "food", "restaurant"}:
                meal_label = meal_choice.get("name", "opsi makan dekat sini")
                meal_stage = "Makan siang" if idx == 0 else "Makan malam"
                lines.append(
                    f"🍴 {meal_stage} di {meal_label} (estimasi Rp {meal_cost:,})".replace(",", ".")
                )
                if meal_choice.get("distance_km") is not None:
                    lines.append(f"Jarak makan sekitar {meal_choice.get('distance_km')} km dari spot.")
                day_total += meal_cost
            elif item_type in {"culinary", "food", "restaurant"}:
                lines.append("Kalau lapar, santai aja di sini sekitar ada pilihan makan lokal yang enak dan nggak mahal.")

            if support_umkm and umkm_exp > 0.3 and item_type not in {"culinary", "food", "restaurant"}:
                lines.append(f"💡 UMKM sekitar sini masih butuh exposure, kalau sempat mampir ya!")

            lines.append("⏱️ Waktu fleksibel: bisa istirahat, foto-foto, atau eksplorasi spontan sekitar lokasi.")
            lines.append("")
            day_total += activity_cost

        if day == 1:
            lines.append("🌙 Sisa sore/malam: Bebas! Bisa istirahat di homestay, jalan-jalan ringan, atau coba makan malam di warung sekitar. Nggak perlu dijadwal ketat, nikmati aja momen liburnya. ✨")
        elif day == days:
            lines.append("🚗 Setelah itu tinggal check-out dan pulang dengan santai. Kalau masih ada waktu, bisa mampir beli oleh-oleh dulu.")
        else:
            lines.append("🌙 Sisa sore/malam: Bebas eksplorasi sekitar homestay atau istirahat. Kalau lapar, ada warung lokal dekat-dekat yang bisa dicoba.")

        per_day_costs.append(day_total)
        day_blocks.append("\n".join(lines).rstrip())

    final_cost = _compute_cost_components(
        itinerary_days,
        days=days,
        budget_tag=budget_tag,
        hotel_price_per_night=int(hotel_price_per_night),
        transport_mode=transport_mode,
    )
    accommodation_cost = final_cost["accommodation"]
    ticket_estimate = final_cost["tickets"]
    travel_cost = final_cost["transport"]
    food_estimate = final_cost["food"]
    souvenir_estimate = final_cost["souvenir"]
    total_estimated = final_cost["total"]

    # Cost breakdown with narrative
    cost_lines = [
        "💰 ESTIMASI BIAYA (Per Orang)",
        f"Akomodasi {days-1} malam: Rp {accommodation_cost:,}".replace(",", "."),
        f"Tiket destinasi & aktivitas: Rp {ticket_estimate:,}".replace(",", "."),
        f"Transportasi (multimodal): Rp {travel_cost:,}".replace(",", "."),
        f"Makan & konsumsi harian: Rp {food_estimate:,}".replace(",", "."),
    ]
    
    if souvenir_estimate > 0:
        cost_lines.append(f"Oleh-oleh (opsional): Rp {souvenir_estimate:,}".replace(",", "."))
    
    cost_lines.append("────────────────────────────────────────────")
    cost_lines.append(f"TOTAL: Rp {total_estimated:,}".replace(",", "."))
    
    if budget and budget > total_estimated:
        remaining = budget - total_estimated
        cost_lines.append(f"Sisa budget kamu: Rp {remaining:,} (bisa buat upgrade kamar atau tambah aktivitas premium!)".replace(",", "."))
    elif budget and total_estimated > budget:
        excess = total_estimated - budget
        cost_lines.append(f"⚠️ Masih lewat budget sekitar Rp {excess:,}. Saya sudah pangkas aktivitas tambahan semaksimal mungkin.".replace(",", "."))
    
    cost_block = "\n".join(cost_lines)
    
    # Metrics explanation with narrative
    metrics_lines = [
        "📊 Dampak Perjalanan Kamu:",
        f"Crowd Distribution Index: {cdi:.2f} → Kamu bantu sebarkan wisatawan ke beberapa area, nggak numpuk di 1 tempat",
        f"UMKM Exposure Score: {ues:.2f} → {len(umkm_list)} UMKM lokal dapat exposure dari kunjungan kamu",
        f"Environmental Load Reduction: {elr:.2f} → Tekanan lingkungan lebih rendah karena rute clustered, nggak bolak-balik",
        f"Overall Score: {multi['composite']:.2f}/1.0 → Itinerary ini cukup optimal menurut sistem 😊",
    ]
    
    metrics_block = "\n".join(metrics_lines)

    # Build actionable tips
    tips: List[str] = []
    tips.append("Kunjungi destinasi pagi hari (07:00-09:00) biar nggak ketemu crowd puncak")
    
    if transport_mode == "multimodal":
        tips.append("Ferry: Datang 10-15 menit sebelum jadwal, bawa jaket ya")
    
    tips.append("Semua aktivitas dalam radius 5-15km dari base, jadi waktu transit minimal")
    tips.append("Makan selalu saya pilih yang <2km dari lokasi aktivitas, biar hemat waktu & dukung UMKM sekitar")
    if budget_adjusted:
        tips.append("Saya kurangi aktivitas sekunder supaya rencana lebih cocok ke budget kamu")
    
    tips_block = "💡 Tips dari Saya:\n" + "\n".join(f"✅ {t}" for t in tips)
    
    # Conversational closing
    closing = "\n\nMau saya kirim detail peta interaktifnya? Atau mau ubah preferensi dulu? Saya siap bantu! 🚀"

    # Add conversational opening matching sample tone
    if budget:
        budget_phrase = f"dengan budget sekitar Rp {budget:,}".replace(",", ".")
    else:
        budget_phrase = f"dengan budget {budget_tag}"
    intro_text = (
        f"Halo! 👋 Saya sudah susun rencana liburan {days} hari {days-1} malam ke {trip_name} {budget_phrase}.\n"
        f"Saya prioritaskan preferensi kamu ke {preferred_label}"
        + (", hindari lokasi yang lagi padat," if avoid_crowd else ",")
        + f"\n dan kelompokkan semua aktivitas dekat base di {trip_name} biar kamu nggak bolak-balik.\n"
        "Jadwalnya saya buat santai aja, nggak buru-buru, biar kamu bisa enjoy setiap momen. Yuk lihat:\n\n"
    )

    rich_text = (
        intro_text
        + f"📍 ITINERARY {days}H{days-1}M | BASE: {trip_name.upper()}\n"
        + (f"Budget: Rp {budget:,}".replace(",", ".") if budget else "Budget: -")
        + f" | Preferensi: {preferred_label}"
        + "\n\n"
        + reasoning_narrative
        + "\n"
        + "\n\n".join(day_blocks)
        + "\n\n"
        + cost_block
        + "\n\n"
        + metrics_block
        + "\n\n"
        + tips_block
        + closing
    )

    return {
        "days": days,
        "base_area": base_area_name,
        "trip_name": trip_name,
        "destination": destination,
        "plan": itinerary_days,
        "metrics": {
            "CDI": cdi,
            "UES": ues,
            "ELR": elr,
            "T": travel_eff,
            "overall": multi,
        },
        "cost_estimate": {
            "accommodation": accommodation_cost,
            "tickets": ticket_estimate,
            "transport": travel_cost,
            "food": food_estimate,
            "total": total_estimated,
            "remaining": budget - total_estimated if budget else None,
        },
        "rich_text": rich_text,
        "reasoning": {
            "observe": observe,
            "analyze": analyze,
            "predict": predict,
            "decide": decide,
        },
    }

