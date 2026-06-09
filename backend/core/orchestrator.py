from backend.agents.planner_agent import plan_trip
from backend.agents.booking_agent import simulate_booking, find_nearby_hotels

from backend.agents.intent_agent import detect_intent
from backend.agents.recommendation_agent import get_recommendation
from backend.agents.route_agent import get_route
from backend.agents.umkm_agent import get_umkm_insight, find_nearby_umkm
from backend.agents.weather_agent import get_weather

from backend.agents.memory_agent import (
    update_memory,
    get_selected_destination,
    get_user_preference,
    set_user_preference,
    clear_user_preference,
)
from backend.agents.personalization_agent import personalize
from backend.agents.decision_agent import decide
from backend.agents.simulation_agent import simulate_impact, simulate_scenario, simulate_itinerary_impact
from backend.core.metrics import format_metrics_display
from backend.agents.crowd_agent import estimate_crowd

from backend.core.llm_client import generate_reasoning
from backend.core.agent_mapping import get_agent_flow
from backend.services.location_service import get_locations
from backend.services.destination_service import get_destination_detail, merge_destination_info

try:
    from backend.demo_fastapi import analyze_destination as analyze_demo_destination
except Exception:
    analyze_demo_destination = None


def _parse_idr(price_text):
    if not price_text:
        return 0
    digits = "".join(ch for ch in str(price_text) if ch.isdigit())
    return int(digits) if digits else 0


def _build_packing_list(weather, destination_type="general"):
    condition = (weather or {}).get("condition", "").lower()
    temp = (weather or {}).get("temperature", 25)
    items = ["Botol minum", "Powerbank", "Obat pribadi", "Uang tunai secukupnya"]

    if temp <= 20:
        items.extend(["Jaket hangat", "Pakaian ganti tebal"])
    elif temp >= 30:
        items.extend(["Topi", "Sunscreen"])
    else:
        items.extend(["Jaket tipis", "Pakaian ganti ringan"])

    if "rain" in condition or "hujan" in condition or "cloud" in condition:
        items.append("Payung/jas hujan")

    if destination_type in ["nature", "viewpoint"]:
        items.extend(["Sepatu nyaman", "Tas kecil trekking"])
    if destination_type in ["cultural", "religious"]:
        items.append("Pakaian sopan")

    # preserve order while deduplicating
    seen = set()
    result = []
    for i in items:
        if i not in seen:
            seen.add(i)
            result.append(i)
    return result


def _estimate_trip_budget(route_preview, hotels):
    # transport estimate
    transport = 50000
    if route_preview:
        ferry_cost = ((route_preview.get("ferryRoute") or {}).get("cost_idr") or 0)
        if ferry_cost:
            transport = int(ferry_cost) + 30000  # local transfer + ferry
        else:
            driving_duration = (
                route_preview.get("routeOptions", {})
                .get("drivingOnly", {})
                .get("best", {})
                .get("duration_min")
            )
            if driving_duration:
                transport = max(35000, int(driving_duration * 500))

    # hotel estimate
    hotel = 300000
    hotel_list = (hotels or {}).get("hotels") or []
    if hotel_list:
        parsed = [_parse_idr(h.get("price")) for h in hotel_list[:3]]
        parsed = [p for p in parsed if p > 0]
        if parsed:
            hotel = int(sum(parsed) / len(parsed))

    meals = 90000
    tiket = 25000
    misc = 50000
    total = transport + hotel + meals + tiket + misc

    return {
        "transport": transport,
        "hotel": hotel,
        "meals": meals,
        "ticket": tiket,
        "misc": misc,
        "total_estimate": total,
    }


def _extract_constraints(message):
    msg = message.lower()
    constraints = {
        "budget": None,
        "duration": None,
        "nights": None,
        "interests": [],
        "avoid_crowd": any(k in msg for k in ["hindari tempat ramai", "hindari ramai", "tidak terlalu ramai", "nggak terlalu ramai", "sepi"]),
        "support_umkm": any(k in msg for k in ["support umkm", "bantu umkm", "membantu umkm", "ekonomi warga"]),
        "transport_hint": None,
    }

    import re

    def _parse_amount_text(raw_amount: str) -> float:
        token = (raw_amount or "").strip()
        if not token:
            return 0.0

        # Normalize thousand/decimal separators safely.
        # Examples:
        # - 2.5  -> 2.5
        # - 2,5  -> 2.5
        # - 2.500 -> 2500
        # - 1.250.000 -> 1250000
        if "." in token and "," in token:
            token = token.replace(".", "").replace(",", ".")
        elif "," in token:
            token = token.replace(",", ".")
        elif token.count(".") > 1:
            token = token.replace(".", "")
        elif "." in token:
            left, right = token.split(".", 1)
            if len(right) == 3 and left.isdigit() and right.isdigit():
                token = left + right

        try:
            return float(token)
        except ValueError:
            return 0.0

    budget_match = re.search(
        r"(?:bu[g]?det|budget|anggaran|dana|uang|maks(?:imal)?)\s*(?:di|sekitar|=|:)?\s*(?:rp\s*|idr\s*)?([\d\.,]+)\s*(jt|juta|rb|ribu|k|m|miliar)?\b",
        msg,
    )
    if not budget_match:
        budget_match = re.search(r"(?:rp\s*|idr\s*)?([\d\.,]+)\s*(jt|juta|rb|ribu|k|m|miliar)\b", msg)
    if budget_match:
        amount = _parse_amount_text(budget_match.group(1))
        unit = (budget_match.group(2) or "").strip()
        if unit in ["jt", "juta"]:
            amount *= 1_000_000
        elif unit in ["rb", "ribu", "k"]:
            amount *= 1_000
        elif unit in ["miliar", "m"]:
            amount *= 1_000_000_000
        elif unit == "" and amount <= 20:
            # Common conversational shorthand: "budget 5" => 5 juta
            amount *= 1_000_000
        constraints["budget"] = int(amount)

    duration_match = re.search(r"(\d+)\s*hari(?:\s*(\d+)\s*malam)?", msg)
    if not duration_match:
        duration_match = re.search(r"(\d+)\s*h(?:\s*(\d+)\s*m)?\b", msg)
    if not duration_match:
        duration_match = re.search(r"(\d+)\s*d(?:\s*(\d+)\s*n)?\b", msg)

    if duration_match:
        constraints["duration"] = max(1, min(14, int(duration_match.group(1))))
        if duration_match.group(2):
            constraints["nights"] = int(duration_match.group(2))
        elif constraints["duration"] >= 2:
            constraints["nights"] = constraints["duration"] - 1
    else:
        nights_only_match = re.search(r"(\d+)\s*malam", msg)
        if nights_only_match:
            constraints["nights"] = int(nights_only_match.group(1))
            constraints["duration"] = constraints["nights"] + 1

    if any(k in msg for k in ["kapal", "ferry", "pelabuhan", "dermaga", "laut", "perahu"]):
        constraints["transport_hint"] = "kapal"
    elif any(k in msg for k in ["darat", "mobil", "motor", "driving", "jalan raya"]):
        constraints["transport_hint"] = "darat"

    interest_map = {
        "alam": "nature",
        "budaya": "culture",
        "kuliner": "culinary",
        "foto": "photogenic",
        "instagramable": "photogenic",
        "romantis": "romantic",
        "keluarga": "family",
    }
    for key, value in interest_map.items():
        if key in msg:
            constraints["interests"].append(value)

    return constraints


def _build_agentic_trace(observe=None, analyze=None, simulate=None, decide=None, act=None):
    return {
        "observe": observe or [],
        "analyze": analyze or [],
        "simulate": simulate or [],
        "decide": decide or [],
        "act": act or [],
    }


def _summarize_recommendations(scored, limit=3):
    summary = []
    for item in scored[:limit]:
        dest = item.get("destination", {})
        crowd = item.get("crowd", {})
        summary.append({
            "name": dest.get("name"),
            "score": item.get("composite_score"),
            "crowd": crowd.get("score"),
            "weather": item.get("weather", {}).get("condition"),
            "reason": item.get("explanation"),
            "lat": dest.get("lat"),
            "lng": dest.get("lng"),
            "area": dest.get("area"),
            "type": dest.get("type"),
        })
    return summary


def _wants_nearby(message):
    """Detect if user is explicitly asking for nearby places."""
    msg_lower = message.lower()
    nearby_keywords = [
        "sekitar", "terdekat", "dekat", "nearby", "near",
        "sekitar saya", "dekat sini", "dekat saya",
        "terdekat dari", "paling dekat", "closest"
    ]
    return any(kw in msg_lower for kw in nearby_keywords)


def _find_destination_by_name(name):
    """Find a destination by name from the locations database."""
    locations = get_locations()
    name_lower = name.lower()
    for loc in locations:
        if loc["name"].lower() == name_lower:
            return loc
    return None


def _find_demo_destination_from_message(message):
    """Detect a demo destination name mentioned in a user message."""
    if not analyze_demo_destination:
        return None
    msg_lower = (message or "").lower()
    for candidate in ["parapat", "tongging", "balige"]:
        if candidate in msg_lower:
            return analyze_demo_destination(candidate)
    return None


def _wants_outdoor(message):
    """Detect outdoor/nature-oriented recommendation requests."""
    msg_lower = (message or "").lower()
    return any(
        keyword in msg_lower
        for keyword in [
            "outdoor",
            "alam",
            "nature",
            "nature trip",
            "wisata alam",
            "view",
            "viewpoint",
            "hiking",
            "trekking",
            "camping",
            "pantai",
            "air terjun",
            "waterfall",
        ]
    )


def _has_location_context(message, selected_destination=None, lat=None, lng=None):
    """Detect whether the request already has enough geographic context."""
    msg_lower = (message or "").lower()
    if selected_destination:
        return True
    if lat is not None and lng is not None:
        return True
    return any(
        keyword in msg_lower
        for keyword in [
            "sekitar saya",
            "dekat saya",
            "dekat sini",
            "lokasi saya",
            "area tertentu",
            "daerah tertentu",
            "parapat",
            "tongging",
            "balige",
            "samosir",
            "sopo",
            "silalahi",
        ]
    )


def _prioritize_outdoor_recommendations(ranked):
    """Bring outdoor-friendly destinations to the top of a ranked list."""
    outdoor_types = {"nature", "viewpoint", "beach", "camping"}
    return sorted(
        ranked,
        key=lambda item: (
            item.get("type") in outdoor_types,
            item.get("score", 0),
        ),
        reverse=True,
    )


def _find_explicit_destination_from_message(message):
    """Find a real destination explicitly mentioned in the user's message."""
    msg_lower = (message or "").lower()
    for loc in get_locations():
        name = (loc.get("name") or "").strip()
        if name and name.lower() in msg_lower:
            return loc
    return None


def _infer_food_scope(message, selected_destination=None, lat=None, lng=None):
    """Infer which location context the user means for nearby food requests."""
    msg_lower = (message or "").lower()

    current_location_keywords = [
        "sekitar saya",
        "dekat saya",
        "dekat sini",
        "lokasi saya",
        "sekitar lokasi saya",
        "sekitar posisiku",
        "di sekitar saya",
    ]
    itinerary_keywords = [
        "itinerary",
        "jadwal",
        "rencana",
        "plan",
        "trip",
        "perjalanan",
        "destinasi yang dipilih",
        "destinasi saya",
    ]
    explicit_area = _find_explicit_destination_from_message(message)

    if any(keyword in msg_lower for keyword in current_location_keywords):
        return {
            "scope": "current_location",
            "destination": None,
        }

    if explicit_area:
        return {
            "scope": "specific_area",
            "destination": explicit_area,
        }

    if selected_destination:
        return {
            "scope": "itinerary_area",
            "destination": selected_destination,
        }

    if lat is not None and lng is not None and any(keyword in msg_lower for keyword in ["sekitar", "dekat", "nearby", "near"]):
        return {
            "scope": "current_location",
            "destination": {"name": "Lokasi Saya", "lat": lat, "lng": lng},
        }

    if any(keyword in msg_lower for keyword in itinerary_keywords):
        return {
            "scope": "itinerary_area",
            "destination": None,
        }

    return {
        "scope": "unclear",
        "destination": None,
    }


async def handle_chat(message, lat=None, lng=None, user_id="default_user", selected_destination=None, mobile_data=None):

    # 1. INTENT
    intent = detect_intent(message)

    pending_food_scope = get_user_preference(user_id, "pending_food_scope", False)
    if pending_food_scope and intent not in {"itinerary", "route", "weather", "select_destination", "nearby_hotel", "simulation"}:
        intent = "nearby_food"

    # 2. MEMORY
    memory = update_memory(user_id, message)

    agent_flow = get_agent_flow(intent, message)

    response = {
        "intent": intent,
        "reply": "",
        "data": {"agent_flow": agent_flow}
    }

    # =========================
    # RECOMMENDATION FLOW
    # =========================
    if intent == "recommendation":

        demo_overtourism = _find_demo_destination_from_message(message)
        if demo_overtourism and demo_overtourism.get("crowd", 0) >= 80:
            alt_names = [a.get("name") for a in (demo_overtourism.get("alternatives") or []) if a.get("name") != demo_overtourism.get("name")]
            alt_lines = []
            for idx, alt in enumerate((demo_overtourism.get("alternatives") or [])[1:3], start=1):
                alt_lines.append(f"{idx}. {alt.get('name')} — Crowd {alt.get('crowd')}%")

            response["reply"] = (
                f"⚠️ {demo_overtourism['name']} sedang mengalami kepadatan wisatawan tinggi ({demo_overtourism['crowd']}%).\n\n"
                f"Toba AI merekomendasikan {demo_overtourism['recommendation']} sebagai alternatif wisata hari ini.\n\n"
                "Alasan rekomendasi:\n"
                f"• Crowd density lebih rendah\n"
                f"• Cuaca lebih stabil\n"
                f"• Perjalanan lebih optimal\n"
                f"• Membantu pemerataan wisata dan UMKM lokal\n\n"
                "Alternative Destination:\n"
                + "\n".join(alt_lines)
            )
            response["data"].update({
                "overtourism": demo_overtourism,
                "destination": {"name": demo_overtourism.get("name")},
                "alternative_destinations": demo_overtourism.get("alternatives") or [],
                "trace": _build_agentic_trace(
                    observe=[f"Intent: recommendation", f"Demo destination: {demo_overtourism.get('name')}"],
                    analyze=["Crowd Agent: destination crowded", "Decision Agent: choose lower-crowd alternative"],
                    simulate=[{"selected": demo_overtourism.get("recommendation")}],
                    decide=[{"selected": demo_overtourism.get("recommendation"), "reason": "lower crowd"}],
                    act=["Render overtourism recommendation output"],
                ),
            })
            return response

        wants_outdoor = _wants_outdoor(message)
        has_context = _has_location_context(message, selected_destination, lat=lat, lng=lng)

        if wants_outdoor and not has_context:
            response["reply"] = (
                "Kalau untuk wisata outdoor, kamu maksudnya di area itinerary, area tertentu, atau sekitar lokasi kamu sekarang?"
            )
            response["data"].update({
                "followUpText": "Pilih konteks lokasi dulu supaya saya bisa kasih rekomendasi outdoor yang paling relevan.",
            })
            set_user_preference(user_id, "pending_food_scope", False)
            return response

        # Only consider distance if user explicitly asks for nearby places
        consider_distance = _wants_nearby(message) or wants_outdoor
        scored_recs = get_recommendation(
            user_lat=lat, user_lng=lng,
            consider_distance=consider_distance,
            top_n=5
        )

        # GUARD: kalau kosong
        if not scored_recs:
            return {
                "intent": intent,
                "reply": "Maaf, tidak ada destinasi yang tersedia saat ini.",
                "data": {}
            }

        # Build ranked list with explanations
        ranked = decide(scored_recs)

        if wants_outdoor:
            ranked = _prioritize_outdoor_recommendations(ranked)

        # Realtime result cards are rendered on the frontend, so keep reply minimal.
        top = ranked[0]
        response["reply"] = ""
        response["data"].update({
            "destinations": ranked,
            "top_destination": top,
            "focus": "outdoor" if wants_outdoor else "general",
            "trace": _build_agentic_trace(
                observe=[
                    "Intent: recommendation",
                    f"Top candidates: {len(ranked)}",
                    "Focus: outdoor" if wants_outdoor else "Focus: general",
                ],
                analyze=[
                    "Recommendation Agent menyiapkan kandidat destinasi",
                    "Decision Agent menyeimbangkan crowd, cuaca, jarak, dan rating",
                ] + (["Outdoor request: prioritizing nature-friendly destinations"] if wants_outdoor else []),
                simulate=[
                    {"top_destinations": [d.get("name") for d in ranked[:3]]},
                ],
                decide=[
                    {"selected": top.get("name"), "reason": top.get("reason")},
                ],
                act=[
                    "Kirim daftar rekomendasi ke frontend",
                    "Tandai destinasi teratas sebagai opsi pick berikutnya",
                ],
            ),
        })
        clear_user_preference(user_id, "pending_food_scope")

    # =========================
    # ITINERARY FLOW (RICH)
    # =========================
    elif intent == "itinerary":
        from backend.agents.itinerary_rich_agent import generate_itinerary_rich

        # Rich itinerary already handles duration/budget/crowd filters + structured plan
        saved_dest = get_selected_destination(user_id)
        target = saved_dest if saved_dest else _find_destination_by_name("Danau Toba") or {"name": "Danau Toba"}

        # If user mentions a destination name, pick it
        msg_lower = (message or "").lower()
        locations = get_locations()
        for loc in locations:
            loc_name = loc.get("name")
            if loc_name and loc_name.lower() in msg_lower:
                target = loc
                break

        constraints = _extract_constraints(message)

        # =========================
        # OVER TOURISM GUARD (DEMO)
        # =========================
        warning_text = None
        original_target_name = target.get("name") if isinstance(target, dict) else None

        # For demo requirement: Parapat -> alternatives when crowd is ramai (over tourism)
        over_tourism_candidates = {
            "parapat": ["Tongging", "Silalahi", "Balige"],
        }

        alt_list = None
        if isinstance(original_target_name, str):
            key = original_target_name.strip().lower()
            if key in over_tourism_candidates:
                # FORCE demo overtourism: kalau targetnya Parapat, langsung masuk skenario over-tourism
                alt_list = over_tourism_candidates[key]

                # pick alternative terbaik (tetap pakai preferensi level sepi/sedang, tapi TIDAK memblokir output warning)
                chosen_alt = alt_list[0]
                for alt_name in alt_list:
                    alt_crowd = estimate_crowd(alt_name, baseline_crowd=0.4)
                    if alt_crowd.get("level") in ["sedang", "sepi"]:
                        chosen_alt = alt_name
                        break

                alt_loc = _find_destination_by_name(chosen_alt)
                if alt_loc:
                    target = alt_loc

                warning_text = (
                    f"⚠️ Terpantau kepadatan wisatawan sedang tinggi di {original_target_name} hari ini. "
                    "Ini berpotensi membuat antre panjang dan pengalaman kurang nyaman.\n"
                    "Untuk tetap dapat pengalaman serupa dengan crowd yang lebih rendah, alternatif terbaik hari ini:\n"
                    f"1) {alt_list[0]}\n"
                    f"2) {alt_list[1]}\n"
                    f"3) {alt_list[2]}\n"
                    f"Balas dengan: “Pilih {alt_list[0]}” / “Pilih {alt_list[1]}” / “Pilih {alt_list[2]}”."
                )

        rich = generate_itinerary_rich(target, constraints=constraints)

        plan = rich.get("plan") or {}
        rich_text = rich.get("rich_text")

        # Prefix warning for demo scenario
        if warning_text:
            response["reply"] = warning_text + "\n\n" + (rich_text or f"📅 Rencana perjalanan ke {target.get('name')}")
        else:
            response["reply"] = rich_text or f"📅 Rencana perjalanan ke {target.get('name')}"

        response["data"].update({
            "constraints": constraints,
            "destination": target,
            "plan": plan,
            "rich_text": rich_text,
            "metrics": rich.get("metrics"),
            "trace": _build_agentic_trace(
                observe=["Intent: itinerary"],
                analyze=["Itinerary rich agent: crowd/weather/UMKM + multi-objective metrics"],
                simulate=["Predict/decide heuristically"],
                decide=[{"selected": target.get("name") if isinstance(target, dict) else None}],
                act=["Render itinerary + impact metrics"],
            ),
        })

    # =========================
    # SELECT DESTINATION FLOW
    # =========================
    elif intent == "select_destination":
        # Try to extract destination name from message
        dest_name = None

        if selected_destination and isinstance(selected_destination, dict):
            dest_name = selected_destination.get("name")
        else:
            locations = get_locations()
            msg_lower = message.lower()
            for loc in locations:
                if loc["name"].lower() in msg_lower:
                    dest_name = loc["name"]
                    selected_destination = loc
                    break

        if not dest_name or not selected_destination:
            response["reply"] = "Maaf, saya tidak tahu destinasi mana yang Anda maksud. Silakan pilih dari daftar rekomendasi."
            return response

        # Save to memory
        update_memory(user_id, message, selected_destination=selected_destination)

        # Get destination detail (jam operasi, harga, dll)
        dest_detail = get_destination_detail(dest_name)
        if dest_detail:
            selected_destination = merge_destination_info(selected_destination, dest_detail)

        # Get weather and crowd for the selected destination
        weather = get_weather(dest_name, selected_destination.get("area"))
        crowd = estimate_crowd(dest_name, selected_destination.get("baseline_crowd", 0.5))

        # Proactive bundle: UMKM + Hotel + Route preview + Cost + Packing list
        umkm_insight = get_umkm_insight(dest_name, weather, selected_destination=selected_destination)
        nearby_umkm = find_nearby_umkm(selected_destination)
        hotels = find_nearby_hotels(selected_destination)

        route_preview = None
        if (
            lat is not None
            and lng is not None
            and selected_destination.get("lat") is not None
            and selected_destination.get("lng") is not None
        ):
            try:
                route_preview = get_route(
                    lat,
                    lng,
                    dest_name,
                    selected_destination.get("area"),
                    dest_coords={
                        "lat": selected_destination.get("lat"),
                        "lng": selected_destination.get("lng"),
                    },
                )
            except Exception as route_err:
                print("SELECT_DESTINATION ROUTE PREVIEW ERROR:", route_err)

        packing_list = _build_packing_list(weather, selected_destination.get("type", "general"))
        budget = _estimate_trip_budget(route_preview, hotels)

        top_hotels = (hotels.get("hotels") or [])[:2]
        top_umkm = (nearby_umkm.get("umkm_list") or [])[:3]

        sim_result = simulate_scenario(
            destination_name=dest_name,
            baseline_crowd=crowd.get("score", 0.5),
            umkm_count=max(1, nearby_umkm.get("count", 0)),
            environmental_baseline=0.7,
            intent="select_destination",
        )
        cuet = sim_result.get("act", {}).get("metrics_display", {}).get("multi_objective", {})

        reply_lines = [
            f"✅ **{dest_name}** berhasil dipilih!",
            "",
            "",
            f"📌 Nama: {dest_name}",
            f"📍 Area: {selected_destination.get('area', 'Danau Toba')}",
            f"🎫 Tipe: {selected_destination.get('type', 'nature')}",
            "",
            f"👥 **Kondisi Real-Time:**",
            f"   • Kepadatan: {crowd['score']*100:.0f}% ({crowd['level']})",
            f"   • Trend: {crowd['trend']}",
            f"   • Waktu terbaik: Pagi atau sore hari",
            "",
            f"🌤️ **Cuaca Hari Ini:**",
            f"   • Suhu: {weather['temperature']}°C",
            f"   • Kondisi: {weather['condition']}",
            f"   • Kelembaban: {weather.get('humidity', 75)}%",
            "",
        ]

        if route_preview:
            fastest = route_preview.get("fastestMode")
            route_options = route_preview.get("routeOptions", {})
            driving_min = route_options.get("drivingOnly", {}).get("best", {}).get("duration_min")
            kapal_min = route_options.get("multimodalKapal", {}).get("best", {}).get("duration_min")
            ferry_cost = (route_preview.get("ferryRoute") or {}).get("cost_idr", 10000)

            reply_lines.extend([
                "",
                f"**Opsi 1: Multimodal (Darat + Ferry) {'- RECOMMENDED ✅' if fastest == 'kapal' else ''}**",
                "",
                f"🚗 Darat: ~{driving_min} menit" if driving_min else "🚗 Darat: waktu tidak diketahui",
                f"🚢 Kapal: ~{kapal_min} menit (cost: Rp {ferry_cost:,})" if kapal_min else "🚢 Kapal: estimasi tidak tersedia",
                "",
                f"⚖️ **Rekomendasi Agent:** Pilih {'Kapal (lebih cepat & pengalaman unik)' if fastest == 'kapal' else 'Darat (lebih sederhana)'}",
                "",
            ])

        if top_hotels:
            reply_lines.extend([""])
            for idx, h in enumerate(top_hotels, 1):
                reply_lines.append(f"{idx}. **{h.get('name')}** ⭐ {h.get('rating', 4.0)}")
                reply_lines.append(f"   📍 {h.get('distance_km', 0)} km | 💰 {h.get('price', 'N/A')}/malam")
                reply_lines.append("")

        if top_umkm:
            reply_lines.extend([""])
            for idx, u in enumerate(top_umkm, 1):
                reply_lines.append(f"{idx}. **{u.get('name')}** ({u.get('type')}) ⭐ {u.get('rating', 4.0)}")
                reply_lines.append(f"   📍 {u.get('distance_km', 0)} km")
                reply_lines.append("")

        reply_lines.extend([
            "",
            "**Transportasi:**",
            f"   • Darat: Rp {budget.get('transport', 50000):,}",
            "",
            "**Penginapan:**",
            f"   • Per malam: Rp {budget.get('hotel', 300000):,}",
            "",
            "**Konsumsi:**",
            f"   • Makan siang: Rp {budget.get('meals', 90000):,}",
            "",
            "**Tiket & Aktivitas:**",
            f"   • Tiket masuk: Rp {budget.get('ticket', 25000):,}",
            "",
            "**Lainnya:**",
            f"   • Souvenir/contingency: Rp {budget.get('misc', 50000):,}",
            "",
            f"💵 **Total Estimasi per Orang: Rp {budget.get('total_estimate', 500000):,}**",
            "",
        ])

        reply_lines.extend([
            "🎒 **PERLENGKAPAN YANG DISARANKAN:**",
            "",
        ])
        for item in packing_list[:10]:
            reply_lines.append(f"   • {item}")
        reply_lines.append("")

        if cuet:
            reply_lines.extend([
                "",
                f"📊 Crowd Distribution (C): {cuet.get('C', 0):.2f} ✓",
                f"💰 UMKM Exposure (U): {cuet.get('U', 0):.2f} ✓",
                f"🌱 Environmental Load (E): {cuet.get('E', 0):.2f} ✓",
                f"⏱️ Travel Efficiency (T): {cuet.get('T', 0):.2f} ✓",
                "",
                f"🎯 **Overall Score: {cuet.get('composite', 0):.2f}/1.0**",
                "",
            ])

        reply_lines.append("")
        response["reply"] = (
            f"✅ {dest_name} berhasil dipilih. "
            "Detail rute, biaya, penginapan, UMKM, dan perlengkapan sudah ditampilkan di bawah."
        )

        followUpOptions = [
            {"label": "🗺️ Mulai Navigasi", "action": f"Mulai navigasi ke {dest_name}"},
            {"label": "💰 Lihat Detail Biaya", "action": f"Tunjukkan detail biaya lengkap untuk {dest_name}"},
        ]
        if top_hotels:
            followUpOptions.append({"label": "🏨 Lihat Penginapan Lainnya", "action": f"Cari lebih banyak penginapan di sekitar {dest_name}"})
        if top_umkm:
            followUpOptions.append({"label": "🍽️ Lihat UMKM Lainnya", "action": f"Tunjukkan semua UMKM di area {dest_name}"})
        followUpOptions.extend([
            {"label": "📅 Tambah ke Itinerary", "action": f"Buatkan itinerary 1 hari untuk {dest_name}"},
            {"label": "💾 Simpan ke Favorit", "action": f"Simpan {dest_name} ke daftar favorit"},
        ])

        response["data"].update({
            "selected_destination": selected_destination,
            "weather": weather,
            "crowd": crowd,
            "nearby_umkm": nearby_umkm,
            "umkm_insight": umkm_insight,
            "hotels": hotels,
            "budget_estimate": budget,
            "packing_list": packing_list,
            "route_preview": {
                "fastestMode": (route_preview or {}).get("fastestMode"),
                "routeOptions": (route_preview or {}).get("routeOptions"),
                "ferryRoute": (route_preview or {}).get("ferryRoute"),
            },
            "metrics": {
                "multi_objective": cuet,
            },
            "followUpOptions": followUpOptions,
            "followUpText": "Kalau mau lanjut, cukup tulis saja: apakah kamu mau saya buat estimasi biaya untuk berapa orang, berapa hari, dan transportasi apa yang dipakai? Atau mau cari rute, penginapan, dan UMKM di sekitar destinasi ini.",
            "trace": _build_agentic_trace(
                observe=[
                    f"Cuaca: {weather['condition']} {weather['temperature']}C",
                    f"Crowd: {crowd['level']} ({crowd.get('score')})",
                ],
                analyze=[
                    "Memory menyimpan destinasi terpilih",
                    "UMKM & Hotel dipindai otomatis",
                    "Route preview dihitung otomatis",
                ],
                simulate=[
                    {
                        "budget": budget,
                        "top_hotel_count": len(top_hotels),
                        "top_umkm_count": len(top_umkm),
                    }
                ],
                decide=[
                    {
                        "decision": "kirim paket lengkap pasca-pilih destinasi",
                        "reason": "minim friction, user tidak perlu prompt ulang",
                    }
                ],
                act=[
                    "Kirim detail biaya, perlengkapan, hotel, UMKM, dan preview rute",
                    f"Sajikan {len(followUpOptions)} opsi follow-up untuk interaksi berikutnya",
                ],
            ),
        })

    # =========================
    # ROUTE FLOW (SMART ROUTING)
    # =========================
    elif intent == "route":
        saved_dest = get_selected_destination(user_id)

        end_coords = None
        end_name = None
        end_area = None

        if saved_dest:
            end_coords = {
                "lat": saved_dest.get("lat"),
                "lng": saved_dest.get("lng")
            }
            end_name = saved_dest.get("name")
            end_area = saved_dest.get("area")

        if not end_coords:
            locations = get_locations()
            msg_lower = message.lower()
            for loc in locations:
                if loc["name"].lower() in msg_lower:
                    end_coords = {"lat": loc["lat"], "lng": loc["lng"]}
                    end_name = loc["name"]
                    end_area = loc.get("area")
                    break

        if not end_coords:
            response["reply"] = "Maaf, saya tidak tahu tujuan Anda. Silakan pilih destinasi terlebih dahulu."
            return response

        start_lat = lat if lat is not None else 2.684
        start_lng = lng if lng is not None else 98.875

        try:
            msg_lower = message.lower()
            transport_mode = "multimodal" if any(k in msg_lower for k in ["kapal", "ferry", "pelabuhan", "dermaga", "laut", "perahu"]) else "driving"

            route_data = get_route(
                start_lat,
                start_lng,
                end_name or "destinasi",
                end_area,
                dest_coords=end_coords
            )

            response["reply"] = route_data.get("explanation", "Rute berhasil dibuat.")
            response["data"].update({
                "route": route_data.get("segments") or route_data.get("best", {}).get("path"),
                "start": {"lat": start_lat, "lng": start_lng},
                "end": end_coords,
                "destination_name": end_name,
                "total_distance_km": route_data.get("total_distance_km") or route_data.get("best", {}).get("distance_km"),
                "total_duration_min": route_data.get("total_duration_min") or route_data.get("best", {}).get("duration_min"),
                "transport_mode": route_data.get("mode") or transport_mode,
                "routeOptions": route_data.get("routeOptions"),
                "fastestMode": route_data.get("fastestMode"),
                "ferryRoute": route_data.get("ferryRoute"),
                "trace": _build_agentic_trace(
                    observe=[
                        f"Start: {start_lat},{start_lng}",
                        f"End: {end_name or 'destinasi'}",
                        f"Mode hint: {transport_mode}",
                    ],
                    analyze=[
                        "Route Agent menghitung darat dan multimodal ferry",
                        "Decision Agent membandingkan durasi",
                    ],
                    simulate=[
                        {
                            "driving": route_data.get("routeOptions", {}).get("drivingOnly", {}).get("best", {}).get("duration_min"),
                            "kapal": route_data.get("routeOptions", {}).get("multimodalKapal", {}).get("best", {}).get("duration_min"),
                        }
                    ],
                    decide=[{"fastestMode": route_data.get("fastestMode")}],
                    act=["Tampilkan rute tercepat di UI"],
                ),
            })

        except Exception:
            import traceback
            traceback.print_exc()
            response["reply"] = "Maaf, gagal membuat rute. Coba lagi nanti."

    # =========================
    # SUSTAINABILITY FLOW
    # =========================
    elif intent == "sustainability":
        from backend.agents.recommendation_agent import get_sustainable_recommendation
        from backend.core.metrics import calculate_cdi as calc_cdi

        constraints = _extract_constraints(message)
        consider_distance = _wants_nearby(message)

        scored_recs = get_sustainable_recommendation(user_lat=lat, user_lng=lng, top_n=5)

        if not scored_recs:
            return {
                "intent": intent,
                "reply": "Maaf, tidak ada destinasi yang tersedia saat ini.",
                "data": {"agent_flow": agent_flow},
            }

        ranked = decide(scored_recs)
        top = ranked[0]

        all_crowd_scores = [r.get("crowd_score", 0.5) for r in scored_recs]
        cdi = calc_cdi(all_crowd_scores)

        reply_lines = [
            "🌱 REKOMENDASI SUSTAINABLE | HIGH IMPACT, LOW CROWD",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "🔍 Filter Agentic:",
            f"• Crowd density target: rendah (< 40%)",
            f"• Support UMKM: {'prioritas utama' if constraints.get('support_umkm') else 'dipertimbangkan'}",
            f"• Preferensi: {', '.join(constraints.get('interests') or ['general'])}",
            "",
            f"📊 Metrik Keberlanjutan:",
            f"   • CDI (Crowd Distribution): {cdi:.2f}",
            "",
            "📍 Top 3 Destinasi:",
        ]
        for i, dest in enumerate(ranked[:3], 1):
            metrics = dest.get("metrics", {})
            reply_lines.append(f"{i}. {dest['name']} (Score: {dest['score']:.3f})")
            reply_lines.append(f"   • {dest.get('reason', '')}")
            reply_lines.append(f"   • C:{metrics.get('C', '-'):.2f} U:{metrics.get('U', '-'):.2f} E:{metrics.get('E', '-'):.2f} T:{metrics.get('T', '-'):.2f}")
            reply_lines.append("")

        reply_lines.append("⚖️ Mengapa ini direkomendasikan?")
        reply_lines.append("Sistem memprioritaskan crowd rendah, UMKM exposure tinggi, dan dampak lingkungan yang minimal.")
        reply_lines.append("")
        reply_lines.append(format_metrics_display(top.get("metrics", {})))

        response["reply"] = "\n".join(reply_lines)
        response["data"].update({
            "constraints": constraints,
            "destinations": ranked,
            "top_destination": top,
            "metrics": {
                "CDI": cdi,
                "multi_objective": top.get("metrics", {}),
            },
            "trace": _build_agentic_trace(
                observe=[
                    f"Analisis {len(scored_recs)} destinasi potensial",
                    f"CDI baseline: {cdi:.2f}",
                ],
                analyze=[
                    "Recommendation Agent melakukan ranking dengan bobot keberlanjutan",
                    "Prioritas: Crowd 35%, UMKM 30%, Environmental 20%, Travel 15%",
                ],
                simulate=[
                    {"scenario": "low crowd + high UMKM impact", "expected": "higher UES, lower ELR"}
                ],
                decide=[{"selected": top.get("name"), "reason": top.get("reason")}],
                act=["Tampilkan 3 rekomendasi teratas dengan metrik C/U/E/T"],
            ),
        })

    # =========================
    # NEARBY FOOD / UMKM FLOW
    # =========================
    elif intent == "nearby_food":
        saved_dest = selected_destination or get_selected_destination(user_id)
        food_scope = _infer_food_scope(message, saved_dest, lat=lat, lng=lng)

        if food_scope["scope"] == "unclear":
            response["reply"] = (
                "Maksudmu makanan lokal di area yang mana?\n\n"
                "- Area itinerary atau destinasi yang sedang dipilih\n"
                "- Area tertentu, misalnya Parapat atau Balige\n"
                "- Sekitar lokasi kamu sekarang"
            )
            response["data"].update({
                "followUpText": "Pilih dulu konteks lokasinya supaya saya bisa cari makanan lokal yang paling relevan.",
            })
            set_user_preference(user_id, "pending_food_scope", True)
            return response

        if food_scope["scope"] == "itinerary_area" and not saved_dest:
            response["reply"] = (
                "Saya belum tahu destinasi itinerary yang kamu maksud.\n\n"
                "Kalau kamu mau, sebutkan daerahnya langsung atau pilih destinasi dulu."
            )
            response["data"].update({
                "followUpText": "Kalau sudah punya destinasi, pilih dulu ya. Kalau mau sekitar lokasi kamu, aktifkan lokasi perangkat.",
            })
            set_user_preference(user_id, "pending_food_scope", True)
            return response

        if food_scope["scope"] == "current_location":
            if lat is None or lng is None:
                response["reply"] = (
                    "Untuk cari makanan di sekitar lokasi kamu, aktifkan lokasi dulu ya."
                )
                response["data"].update({
                    "followUpText": "Aktifkan lokasi agar saya bisa cari makanan lokal terdekat dari posisimu.",
                })
                set_user_preference(user_id, "pending_food_scope", True)
                return response

            saved_dest = {
                "name": "Lokasi Saya",
                "lat": lat,
                "lng": lng,
                "area": "sekitar lokasi saya",
            }

        if food_scope["scope"] == "specific_area" and not food_scope.get("destination"):
            response["reply"] = (
                "Sebutkan daerahnya, misalnya Parapat, Balige, atau Samosir, supaya saya bisa cari makanan lokal yang sesuai."
            )
            response["data"].update({
                "followUpText": "Tulis nama daerah yang kamu mau, atau aktifkan lokasi kalau ingin saya cari dari posisimu.",
            })
            set_user_preference(user_id, "pending_food_scope", True)
            return response

        weather = get_weather(saved_dest["name"], saved_dest.get("area"))
        umkm_insight = get_umkm_insight(saved_dest["name"], weather, selected_destination=saved_dest)
        nearby_umkm = find_nearby_umkm(saved_dest)

        reply_lines = [
            f"🍽️ Rekomendasi kuliner sekitar **{saved_dest['name']}**:",
            ""
        ]

        if nearby_umkm.get("umkm_list"):
            for i, place in enumerate(nearby_umkm["umkm_list"][:5], 1):
                reply_lines.append(
                    f"{i}. **{place['name']}** ({place['type']})\n"
                    f"   ⭐ {place['rating']} | 📍 {place['distance_km']} km"
                )

        reply_lines.append("")
        reply_lines.append(f"💡 {umkm_insight['suggestion']}")

        response["reply"] = "\n".join(reply_lines)
        response["data"].update({
            "selected_destination": saved_dest,
            "umkm_insight": umkm_insight,
            "nearby_umkm": nearby_umkm,
        })
        clear_user_preference(user_id, "pending_food_scope")

    # =========================
    # SIMULATION FLOW
    # =========================
    elif intent == "simulation":
        saved_dest = get_selected_destination(user_id)
        target = saved_dest if saved_dest else (_find_destination_by_name("Danau Toba") or {"name": "Danau Toba", "rating": 4.0})

        constraints = _extract_constraints(message)
        impact_target = target if isinstance(target, dict) and "rating" in target else {"rating": 4.0}
        impact = simulate_impact(impact_target)

        baseline_crowd_data = estimate_crowd(target.get("name", "Danau Toba"), target.get("baseline_crowd", 0.5))
        baseline_crowd_score = baseline_crowd_data.get("score", 0.5)

        dest_type = target.get("type", "nature")
        umkm_estimates = {"cultural": 8, "village": 6, "nature": 4, "viewpoint": 3, "religious": 5}
        umkm_count = umkm_estimates.get(dest_type, 4)

        sim_result = simulate_scenario(
            destination_name=target.get("name", "Danau Toba"),
            baseline_crowd=baseline_crowd_score,
            umkm_count=umkm_count,
            environmental_baseline=0.7,
            intent="simulation"
        )

        scenario_a = sim_result["simulate"]["scenario_a"]
        scenario_b = sim_result["simulate"]["scenario_b"]
        decision = sim_result["decide"]

        reply_lines = [
            "🔄 SIMULASI WHAT-IF | PERBANDINGAN SKENARIO",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            f"📍 Target: {target.get('name')}",
            "",
            "👁️ Observe:",
            f"   • Crowd baseline: {baseline_crowd_score:.0%}",
            f"   • UMKM aktif: {umkm_count}",
            "",
            "📊 Perbandingan Skenario:",
            "",
            f"A. {scenario_a['name']}",
            f"   • Crowd: {scenario_a['crowd_percent']}% ({'rendah' if scenario_a['crowd_percent'] < 50 else 'sedang'}))",
            f"   • UMKM open rate: {int(scenario_a['umkm_open_rate']*100)}%",
            f"   • UES (UMKM Exposure): {scenario_a['ues']:.2f}",
            f"   • ELR (Lingkungan): {scenario_a['elr']:.2f}",
            f"   • Skor Komposit: {scenario_a['multi_objective']['composite']:.3f}",
            "",
            f"B. {scenario_b['name']}",
            f"   • Crowd: {scenario_b['crowd_percent']}% ({'rendah' if scenario_b['crowd_percent'] < 50 else 'sedang'}))",
            f"   • UMKM open rate: {int(scenario_b['umkm_open_rate']*100)}%",
            f"   • UES (UMKM Exposure): {scenario_b['ues']:.2f}",
            f"   • ELR (Lingkungan): {scenario_b['elr']:.2f}",
            f"   • Skor Komposit: {scenario_b['multi_objective']['composite']:.3f}",
            "",
            "⚖️ Keputusan Agentic:",
            f"✅ Pilih {decision['recommended_scenario']}",
            f"   {decision['reason']}",
            "",
            format_metrics_display(decision["comparison"]),
        ]

        response["reply"] = "\n".join(reply_lines)
        response["data"].update({
            "constraints": constraints,
            "target": target,
            "impact": impact,
            "scenarios": [scenario_a, scenario_b],
            "simulation_result": sim_result,
            "metrics": {
                "CDI": sim_result["act"]["metrics_display"]["CDI"],
                "UES": sim_result["act"]["metrics_display"]["UES_recommended"],
                "ELR": sim_result["act"]["metrics_display"]["ELR_recommended"],
                "multi_objective": sim_result["act"]["metrics_display"]["multi_objective"],
            },
            "trace": sim_result["trace"],
        })

    # =========================
    # NEARBY HOTEL FLOW
    # =========================
    elif intent == "nearby_hotel":
        saved_dest = get_selected_destination(user_id)

        if not saved_dest:
            response["reply"] = "Silakan pilih destinasi terlebih dahulu agar saya bisa mencari penginapan di sekitarnya."
            return response

        hotels = find_nearby_hotels(saved_dest)

        reply_lines = [
            f"🏨 Rekomendasi penginapan sekitar **{saved_dest['name']}**:",
            ""
        ]

        if hotels.get("hotels"):
            for i, hotel in enumerate(hotels["hotels"][:5], 1):
                reply_lines.append(
                    f"{i}. **{hotel['name']}** ({hotel['type']})\n"
                    f"   ⭐ {hotel['rating']} | 💰 {hotel['price']} | 📍 {hotel['distance_km']} km"
                )

        reply_lines.append("")
        reply_lines.append(f"Tersedia {hotels.get('count', 0)} pilihan penginapan di area {hotels.get('area', 'ini')}.")

        response["reply"] = "\n".join(reply_lines)
        response["data"].update({
            "selected_destination": saved_dest,
            "hotels": hotels
        })

    else:
        response["reply"] = "Maaf, saya tidak mengerti. Coba tanyakan tentang rekomendasi destinasi, rute, rumah makan, atau penginapan."

    return response
