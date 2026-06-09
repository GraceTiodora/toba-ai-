"""Rich Itinerary Agent for Toba AI (formatting-focused rewrite).

This version focuses on improving the produced `rich_text` so it becomes:
- more chat-natural (paragraph style)
- has clearer schedule lines (time + activity + brief plan)
- provides more detailed cost breakdown per day/item
- remains parse-friendly for the current frontend `ItineraryCard` parser
  by keeping the markers:
  - "📍 HARI X ..." headers
  - "💰 ESTIMASI BIAYA" header for budget parsing

Note: Core optimization logic is kept from the existing file as much as possible,
but output formatting has been enhanced.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import math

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


def _calculate_distance_km(coord1: Tuple[float, float], coord2: Tuple[float, float]) -> float:
    """Hitung jarak geodesik antara 2 koordinat (lat, lon).

    Existing implementation referenced `geodesic` but wasn't imported.
    To avoid runtime errors, we fallback to a simple haversine.
    """

    try:
        # If geodesic exists somewhere in runtime, use it.
        from geopy.distance import geodesic  # type: ignore

        return geodesic(coord1, coord2).kilometers
    except Exception:
        # Haversine fallback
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
    for m in scored[:max_results]:
        loc = m[1]
        if not loc.get("name"):
            continue
        out.append(
            {
                "name": loc.get("name"),
                "distance_km": round(m[2], 1),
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
    max_spots: int = 4,
    base_coord: Optional[Tuple[float, float]] = None,
) -> List[Dict[str, Any]]:
    locations = cluster.get("locations", [])
    if not locations:
        return []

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

        crowd_factor = (1.0 - crowd_score) if avoid_crowd else crowd_score

        composite = crowd_factor * 0.35 + type_match * 0.25 + proximity_bonus * 0.25 + rating_bonus * 0.15
        scored.append((composite, loc, crowd))

    scored.sort(key=lambda x: x[0], reverse=True)
    picked = []
    for _, loc, crowd in scored:
        picked.append({"location": loc, "crowd": crowd})
        if len(picked) >= max_spots:
            break

    return picked


def _activity_estimate_cost_idr(item_type: str, budget_tag: str, idx: int, day: int) -> int:
    # Heuristic to feel more plausible and consistent.
    # Non-kuliner: view/trekking/culture.
    if idx == 0 and day == 1:
        return 0
    if idx == 1:
        # lunch day
        return 50_000 if budget_tag == "hemat" else 80_000 if budget_tag == "standar" else 150_000

    if item_type in {"culinary", "food"}:
        return 40_000 if budget_tag == "hemat" else 70_000 if budget_tag == "standar" else 120_000

    return 25_000 if budget_tag == "hemat" else 50_000 if budget_tag == "standar" else 75_000


def generate_itinerary_rich(
    destination: Dict[str, Any],
    constraints: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    constraints = constraints or {}
    days = _extract_days(constraints)
    budget = _extract_budget(constraints)
    budget_tag = _parse_budget_tag(budget)

    msg_interests = constraints.get("interests") or []
    preferred_type = msg_interests[0] if msg_interests else destination.get("type", "nature")
    avoid_crowd = bool(constraints.get("avoid_crowd"))
    support_umkm = bool(constraints.get("support_umkm"))

    all_locations = get_locations() or []
    if not all_locations:
        return {"error": "Tidak ada data destinasi untuk membuat itinerary."}

    base_coord = (destination.get("lat"), destination.get("lng"))
    base_area_name = destination.get("area") or "Samosir"

    candidates = all_locations
    if base_area_name:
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
    crowd_scores: List[float] = []
    umkm_scores: List[float] = []
    env_scores: List[float] = []

    time_slots = {
        1: ["09:00", "12:00", "15:00", "18:00"],
        2: ["07:00", "10:00", "13:00", "16:00"],
        3: ["08:00", "11:00", "14:00", "17:00"],
    }

    used_spots: set[str] = set()

    for day in range(1, days + 1):
        key = f"day_{day}"
        cluster = assigned[day - 1] if day - 1 < len(assigned) else None
        cluster_locs = cluster or {"locations": candidates}

        picked = _pick_spots_with_proximity(
            cluster_locs,
            target_type=preferred_type,
            avoid_crowd=avoid_crowd,
            max_spots=8,
            base_coord=base_coord,
        )

        filtered: List[Dict[str, Any]] = []
        for p in picked:
            loc = p.get("location") or {}
            name = loc.get("name")
            if name and name not in used_spots:
                filtered.append(p)
            if len(filtered) >= 4:
                break

        if len(filtered) < 4:
            for p in picked:
                if len(filtered) >= 4:
                    break
                if p not in filtered:
                    filtered.append(p)

        for p in filtered:
            loc = p.get("location") or {}
            name = loc.get("name")
            if name:
                used_spots.add(name)

        times = time_slots.get(day, time_slots[1])
        day_items: List[Dict[str, Any]] = []

        for idx, item in enumerate(filtered):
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
                radius_km=2.0,
                max_results=3,
            )

            dist = 0.0
            if base_coord[0] is not None and loc.get("lat") is not None and loc.get("lng") is not None:
                dist = _calculate_distance_km(base_coord, (loc.get("lat"), loc.get("lng")))

            crowd_scores.append(crowd.get("score", 0.5))
            env_scores.append(weather_fit)
            umkm_scores.append(exposure if exposure > 0 else 0.3)

            day_items.append(
                {
                    "time": times[idx] if idx < len(times) else "",
                    "name": spot_name,
                    "type": spot_type,
                    "crowd": crowd,
                    "weather": weather,
                    "weather_fit": weather_fit,
                    "umkm_exposure": exposure,
                    "nearby_meals": nearby_meals,
                    "distance_from_base": dist,
                    "area": area,
                    "lat": loc.get("lat"),
                    "lng": loc.get("lng"),
                }
            )

        itinerary_days[key] = day_items

    cdi = calculate_cdi(crowd_scores)
    umkm_count = len(umkm_list) if umkm_list else 6
    ues = calculate_ues(umkm_count, umkm_scores, is_underserved=umkm_count < 5)

    avg_env = sum(env_scores) / len(env_scores) if env_scores else 0.7
    avg_crowd = sum(crowd_scores) / len(crowd_scores) if crowd_scores else 0.5

    transport_mode = "multimodal" if any(
        k in (constraints.get("transport_hint") or "").lower() for k in ["kapal", "ferry", "laut"]
    ) else "driving"

    elr = calculate_elr(avg_env, avg_crowd, transport_mode=transport_mode)

    total_distance = sum(item.get("distance_from_base", 0.0) * 2 for day_items in itinerary_days.values() for item in day_items)
    estimated_duration = 120.0 * days + total_distance * 2

    travel_cost = {"hemat": 90_000, "standar": 150_000, "nyaman": 250_000}.get(budget_tag, 150_000)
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

    avoid_text = "hindari tempat ramai" if avoid_crowd else "tanpa filter crowd ketat"
    budget_text = f"Budget: Rp {budget:,}".replace(",", ".") if budget else "Budget: -"

    observe = [
        f"• Intent: itinerary {days} hari, {budget_tag}",
        f"• Preferensi: {preferred_type}, {avoid_text}",
        f"• Base area: {base_area_name} (minim pindah hotel)",
    ]
    analyze = [
        "• Crowd Agent: estimasi keramaian per aktivitas",
        f"• Weather Agent: kesesuaian cuaca untuk {preferred_type}",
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

    reasoning_block = (
        "🤖 PROSES AGENTIC AI\n"
        + "👁️ Observe:\n" + "\n".join(observe) + "\n"
        + "🧠 Analyze:\n" + "\n".join(analyze) + "\n"
        + "🔮 Predict:\n" + "\n".join(predict) + "\n"
        + "⚖️ Decide:\n" + "\n".join(decide) + "\n"
    )

    # Build day blocks with more natural schedule text
    day_blocks: List[str] = []
    per_day_costs: List[int] = []

    for day in range(1, days + 1):
        key = f"day_{day}"
        day_items = itinerary_days.get(key, [])

        if day == 1:
            title = f"📍 HARI 1: TRANSIT & SETTLE (Base: {base_area_name})"
            intro = "Fokus: tiba, check-in santai, lalu pemanasan ke spot terdekat." 
        elif day == days:
            title = f"📍 HARI {day}: WRAP-UP & KEPULANGAN"
            intro = "Fokus: spot terakhir yang paling worth it + oleh-oleh, lalu pulang." 
        else:
            title = f"📍 HARI {day}: FULL EKSPLORASI CLUSTER {base_area_name.upper()}"
            intro = "Fokus: eksplorasi dalam radius dekat base biar nggak bolak-balik." 

        header = title + "\n" + intro

        lines: List[str] = [header]
        day_total = 0

        times = [it.get("time", "") for it in day_items]

        for idx, item in enumerate(day_items):
            crowd = item["crowd"]
            crowd_level = crowd.get("level", "unknown")
            crowd_pct = int(crowd.get("score", 0.5) * 100)

            weather = item["weather"]
            weather_cond = weather.get("condition", "Unknown")
            weather_temp = weather.get("temperature", "-")

            icon = "🏞️"
            label = "Aktivitas"
            item_type = item.get("type")

            activity_cost = _activity_estimate_cost_idr(item_type, budget_tag, idx, day)
            if idx == 0 and day == 1:
                icon, label, activity_cost = "🚌", "Tiba/Check-in", 0
            elif idx == 1:
                icon, label = "🍽️", "Makan siang"

            if item_type in {"culinary", "food"}:
                icon, label = "🍽️", "Kuliner"

            dist = item.get("distance_from_base", 0)
            meal_line = ""
            if item_type not in {"culinary", "food"}:
                meals = (item.get("nearby_meals") or [])[:3]
                if meals:
                    parts = []
                    for m in meals:
                        price = m.get("price_range") or 50_000
                        parts.append(f"{m.get('name')} (~Rp {int(price):,})")
                    meal_line = " | Rekomendasi makan: " + ", ".join(parts)

            cost_str = f" | Est: Rp {activity_cost:,}".replace(",", ".") if activity_cost > 0 else ""

            line = f"{item['time']} {icon} {item['name']}\n- {label}: 👥 {crowd_level} ({crowd_pct}%) | 🌤️ {weather_cond} {weather_temp}°C{cost_str}"
            if dist:
                line += f" | Jarak dari base: {dist:.1f} km"
            if meal_line:
                line += f"\n  {meal_line}"

            if support_umkm and item.get("umkm_exposure", 0) > 0.3:
                line += f"\n  🏪 Dukung UMKM lokal (exposure: {item['umkm_exposure']:.2f})"

            lines.append(line)

            day_total += activity_cost

        per_day_costs.append(day_total)
        day_blocks.append("\n\n".join(lines))

    accommodation_cost = {"hemat": 200_000, "standar": 350_000, "nyaman": 600_000}.get(budget_tag, 350_000) * max(days - 1, 0)
    ticket_estimate = 75_000
    food_estimate = {"hemat": 80_000, "standar": 120_000, "nyaman": 200_000}.get(budget_tag, 120_000) * 3 * days

    total_estimated = accommodation_cost + ticket_estimate * days + travel_cost + food_estimate

    cost_block = (
        "💰 ESTIMASI BIAYA (Per Orang)\n"
        f"🏨 Akomodasi ({days-1} malam): Rp {accommodation_cost:,}\n".replace(",", ".")
        + f"🎫 Tiket destinasi (~{days} lokasi): Rp {(ticket_estimate * days):,}\n".replace(",", ".")
        + f"🚗 Transportasi ({transport_mode}): Rp {travel_cost:,}\n".replace(",", ".")
        + f"🍽️ Makan & konsumsi: Rp {food_estimate:,}\n".replace(",", ".")
        + "────────────────────────────────────────────\n"
        + f"💵 TOTAL ESTIMASI: Rp {total_estimated:,}\n".replace(",", ".")
        + (
            f"💵 Sisa Budget: Rp {budget - total_estimated:,}\n".replace(",", ".")
            if budget and budget > total_estimated
            else ""
        )
    )

    metrics_block = (
        "📊 IMPACT METRICS (Agentic Optimization)\n"
        "────────────────────────────────────────────\n"
        f"📈 CDI: {cdi:.2f}\n"
        f"💰 UES: {ues:.2f}\n"
        f"🌱 ELR: {elr:.2f}\n"
        f"⏱️ T: {travel_eff:.2f}\n"
        f"🎯 Overall Score: {multi['composite']:.2f}/1.0\n"
    )

    tips: List[str] = []
    if avoid_crowd:
        tips.append("• Datang pagi (07:00-09:00) biar lebih lega")
    if transport_mode == "multimodal":
        tips.append("• Ferry: datang 10-15 menit lebih awal, bawa jaket")
    if budget_tag == "hemat":
        tips.append("• Budget hemat: prioritaskan spot gratis + warung lokal")
    tips.append("• Semua aktivitas dibuat dekat base supaya minim transit")

    tips_block = "💡 TIPS PROAKTIF DARI AGENT\n" + "\n".join(f"✅ {t}" for t in tips) + "\n"

    actions_block = (
        "🎯 LANJUTKAN KE:\n"
        "[🗺️ Lihat Peta Interaktif]  [💾 Simpan Itinerary]\n"
        "[📤 Bagikan]  [🔄 Ubah Preferensi]  [🍽️ Detail Kuliner]\n"
    )

    rich_text = (
        f"📅 ITINERARY {days}H{days-1}M | BASE: {base_area_name.upper()}\n"
        f"{budget_text} | Preferensi: {preferred_type}\n\n"
        f"{reasoning_block}\n"
        + "\n\n".join(day_blocks)
        + "\n\n"
        + cost_block
        + "\n"
        + metrics_block
        + "\n"
        + tips_block
        + "\n"
        + actions_block
    )

    return {
        "days": days,
        "base_area": base_area_name,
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
            "tickets": ticket_estimate * days,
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
        # keep for debugging
        "_per_day_costs": per_day_costs,
    }

