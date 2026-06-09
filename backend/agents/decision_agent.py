"""
Decision Agent for Toba AI.

This agent is responsible for making final recommendations by comparing
scored destinations and building ranked lists with enriched metadata.
It integrates multi-objective optimization metrics (C, U, E, T) into
the decision-making process.
"""

from backend.core.metrics import (
    calculate_multi_objective_score,
    get_default_weights_for_intent,
    format_metrics_display,
)


def decide(scored_destinations):
    """
    Build a ranked list of destinations with scores, reasons, weather notes, and crowd notes.

    Args:
        scored_destinations: list of dicts from recommendation_agent with
                             composite_score, explanation, weather, crowd, destination

    Returns:
        list of ranked destinations with enriched metadata
    """
    if not scored_destinations:
        return []

    ranked = []
    for i, item in enumerate(scored_destinations):
        dest = item["destination"]
        weather = item["weather"]
        crowd = item["crowd"]

        # Weather note
        condition = weather.get("condition", "Unknown")
        temp = weather.get("temperature", 0)
        weather_note = f"{condition}, {temp}°C"
        if condition in ["Sunny", "Clear"]:
            weather_note += " — cuaca ideal"
        elif condition in ["Cloudy"]:
            weather_note += " — masih nyaman"
        elif condition in ["Light Rain", "Foggy"]:
            weather_note += " — bawa pelindung"
        else:
            weather_note += " — perhatikan kondisi"

        # Crowd note
        level = crowd.get("level", "unknown")
        trend = crowd.get("trend", "stabil")
        best_time = crowd.get("best_time", "sekarang")
        crowd_note = f"{level.title()} (trend: {trend}) — {best_time}"

        # Calculate multi-objective metrics if available
        multi_objective = item.get("multi_objective")
        if not multi_objective:
            # Calculate from available data
            crowd_score = item.get("crowd_score", crowd.get("score", 0.5))
            umkm_score = item.get("umkm_potential", 0.5)
            env_score = item.get("environmental_score", 0.7)
            travel_eff = item.get("travel_efficiency", 0.5)
            
            multi_objective = calculate_multi_objective_score(
                crowd_score=crowd_score,
                umkm_score=umkm_score,
                environmental_score=env_score,
                travel_efficiency=travel_eff
            )

        ranked.append({
            "rank": i + 1,
            "name": dest.get("name"),
            "type": dest.get("type"),
            "rating": dest.get("rating"),
            "lat": dest.get("lat"),
            "lng": dest.get("lng"),
            "score": item.get("composite_score", 0),
            "reason": item.get("explanation", ""),
            "weather_note": weather_note,
            "crowd_note": crowd_note,
            "weather": weather,
            "crowd": crowd,
            "area": dest.get("area"),
            "accessibility": dest.get("accessibility"),
            "tags": dest.get("category_tags", []),
            "multi_objective": multi_objective,
            "metrics": {
                "C": multi_objective.get("C", 0),
                "U": multi_objective.get("U", 0),
                "E": multi_objective.get("E", 0),
                "T": multi_objective.get("T", 0),
                "composite": multi_objective.get("composite", 0),
            }
        })

    return ranked


def decide_with_sustainability_focus(scored_destinations):
    """
    Rank destinations with sustainability as the primary focus.
    
    This variant prioritizes:
    1. Low crowd (for distribution)
    2. High UMKM impact
    3. Environmental sustainability
    4. Travel efficiency
    
    Args:
        scored_destinations: List of destination dicts with metrics
    
    Returns:
        Ranked list with sustainability-focused scoring
    """
    if not scored_destinations:
        return []
    
    weights = get_default_weights_for_intent("sustainability")
    
    ranked = []
    for i, item in enumerate(scored_destinations):
        dest = item.get("destination", item)
        crowd_score = item.get("crowd_score", 0.5)
        umkm_score = item.get("umkm_potential", 0.5)
        env_score = item.get("environmental_score", 0.7)
        travel_eff = item.get("travel_efficiency", 0.5)
        
        # Calculate sustainability-focused multi-objective score
        multi_score = calculate_multi_objective_score(
            crowd_score=crowd_score,
            umkm_score=umkm_score,
            environmental_score=env_score,
            travel_efficiency=travel_eff,
            weights=weights
        )
        
        # Build sustainability-specific notes
        sustainability_notes = []
        if crowd_score < 0.4:
            sustainability_notes.append("✅ Keramaian rendah - membantu distribusi wisatawan")
        if umkm_score > 0.6:
            sustainability_notes.append("✅ Dampak UMKM tinggi - mendukung ekonomi lokal")
        if env_score > 0.7:
            sustainability_notes.append("✅ Ramah lingkungan")
        
        ranked.append({
            "rank": i + 1,
            "name": dest.get("name"),
            "type": dest.get("type"),
            "rating": dest.get("rating"),
            "lat": dest.get("lat"),
            "lng": dest.get("lng"),
            "score": multi_score["composite"],
            "reason": "; ".join(sustainability_notes) if sustainability_notes else "Destinasi dengan dampak berkelanjutan",
            "multi_objective": multi_score,
            "metrics": multi_score,
            "sustainability_focus": True,
        })
    
    # Sort by sustainability-focused composite score
    ranked.sort(key=lambda x: x["score"], reverse=True)
    
    return ranked


# ============================================
# MULTI-OBJECTIVE ROUTE SCORING
# ============================================
def score_route_options(driving_route: dict, kapal_route: dict, user_priority: str = "speed"):
    """
    Score route options using multi-objective criteria.
    
    Scoring criteria (normalized 0-10):
    - speed: Time to destination (lower = better)
    - cost: Total travel cost in IDR (lower = better)
    - environment: Environmental impact (higher = better)
    - comfort: Comfort level (subjective rating)
    - convenience: Ferry schedule frequency
    
    Args:
        driving_route: Route data dict with best/path
        kapal_route: Ferry route data dict
        user_priority: "speed" | "environment" | "cost" | "balanced"
    
    Returns:
        dict with scores and recommendation for each route
    """
    scores = {
        "darat": {
            "speed": 0,
            "cost": 0,
            "environment": 0,
            "comfort": 0,
            "convenience": 10,  # Always high for road
            "composite": 0,
            "recommendation": "",
        },
        "kapal": {
            "speed": 0,
            "cost": 0,
            "environment": 0,
            "comfort": 0,
            "convenience": 0,
            "composite": 0,
            "recommendation": "",
        }
    }
    
    # === EXTRACT DATA ===
    darat_best = driving_route.get("best", {})
    kapal_best = kapal_route.get("best", {}) if kapal_route else {}
    
    darat_duration = darat_best.get("duration_min", 999)
    darat_distance = darat_best.get("distance_km", 0)
    darat_cost = 0  # Road travel costs vary by vehicle
    
    kapal_duration = kapal_best.get("duration_min", 999)
    kapal_ferry = kapal_best.get("ferry_route", {})
    kapal_cost = kapal_ferry.get("cost_idr", 60000)
    kapal_env = kapal_ferry.get("environmental_score", 7.5)
    kapal_frequency = kapal_ferry.get("frequency_daily", 2)
    
    # === SPEED SCORE (0-10, higher = faster) ===
    max_time = max(darat_duration, kapal_duration) * 1.5  # Normalize
    scores["darat"]["speed"] = max(0, 10 * (1 - darat_duration / max_time))
    scores["kapal"]["speed"] = max(0, 10 * (1 - kapal_duration / max_time))
    
    # === COST SCORE (0-10, higher = cheaper) ===
    # Estimated road cost: ~Rp1500/km + parking + tolls ~Rp30000
    darat_est_cost = (darat_distance * 1500) + 30000
    max_cost = max(darat_est_cost, kapal_cost) * 1.5
    scores["darat"]["cost"] = max(0, 10 * (1 - darat_est_cost / max_cost))
    scores["kapal"]["cost"] = max(0, 10 * (1 - kapal_cost / max_cost))
    
    # === ENVIRONMENT SCORE (0-10) ===
    # Darat: depends on vehicle type (assume avg car ~5-6)
    # Kapal: use actual environmental score from ferry data
    scores["darat"]["environment"] = 5.5  # Average car emissions
    scores["kapal"]["environment"] = min(10, kapal_env)
    
    # === COMFORT SCORE (0-10) ===
    # Darat: high traffic = lower comfort; highway = higher
    scores["darat"]["comfort"] = 6.5  # Average comfort for road
    scores["kapal"]["comfort"] = 8.0  # Ferry typically comfortable + scenic
    
    # === CONVENIENCE SCORE (0-10) ===
    # Darat: always convenient
    scores["darat"]["convenience"] = 10
    # Kapal: based on frequency
    scores["kapal"]["convenience"] = min(10, kapal_frequency * 1.5)
    
    # === COMPOSITE SCORING ===
    # Weight by user priority
    weights = _get_scoring_weights(user_priority)
    
    for mode in ["darat", "kapal"]:
        composite = (
            scores[mode]["speed"] * weights["speed"] +
            scores[mode]["cost"] * weights["cost"] +
            scores[mode]["environment"] * weights["environment"] +
            scores[mode]["comfort"] * weights["comfort"] +
            scores[mode]["convenience"] * weights["convenience"]
        )
        scores[mode]["composite"] = round(composite, 1)
        scores[mode]["recommendation"] = _build_route_recommendation(mode, scores[mode], user_priority)
    
    return scores


def score_route_with_metrics(driving_route: dict, kapal_route: dict) -> dict:
    """
    Score route options with full C, U, E, T metrics display.
    
    This provides a more comprehensive comparison including:
    - Environmental impact (E)
    - Travel efficiency (T)
    - Crowd considerations (C)
    - Economic impact (U)
    
    Returns:
        dict with detailed metrics for each route option
    """
    base_scores = score_route_options(driving_route, kapal_route, "balanced")
    
    # Add detailed metrics
    darat_best = driving_route.get("best", {})
    kapal_best = kapal_route.get("best", {}) if kapal_route else {}
    kapal_ferry = kapal_best.get("ferry_route", {}) if kapal_best else {}
    
    # Environmental metrics
    darat_carbon = darat_best.get("carbon_kg", 15.0)  # Estimated
    kapal_carbon = kapal_ferry.get("carbon_emissions_kg", 8.0)
    
    # Normalize to 0-1 scale (lower carbon = higher score)
    max_carbon = max(darat_carbon, kapal_carbon) * 1.5
    darat_env_score = max(0, 1 - darat_carbon / max_carbon)
    kapal_env_score = max(0, 1 - kapal_carbon / max_carbon)
    
    # Travel efficiency (from composite / 10)
    darat_travel_eff = base_scores["darat"]["composite"] / 10.0
    kapal_travel_eff = base_scores["kapal"]["composite"] / 10.0
    
    # Crowd impact (ferry helps distribute tourists)
    darat_crowd_impact = 0.4  # Road travel concentrates tourists
    kapal_crowd_impact = 0.8  # Ferry distributes to ports
    
    # UMKM impact (ferry supports port economies)
    darat_umkm = 0.5
    kapal_umkm = 0.7  # Ferry supports multiple port UMKM
    
    result = {
        "darat": {
            **base_scores["darat"],
            "metrics": {
                "E": round(darat_env_score, 2),  # Environmental
                "T": round(darat_travel_eff, 2),  # Travel Efficiency
                "C": round(darat_crowd_impact, 2),  # Crowd Distribution
                "U": round(darat_umkm, 2),  # UMKM Impact
            },
            "carbon_kg": darat_carbon,
        },
        "kapal": {
            **base_scores["kapal"],
            "metrics": {
                "E": round(kapal_env_score, 2),
                "T": round(kapal_travel_eff, 2),
                "C": round(kapal_crowd_impact, 2),
                "U": round(kapal_umkm, 2),
            },
            "carbon_kg": kapal_carbon,
        }
    }
    
    return result


def _get_scoring_weights(priority: str) -> dict:
    """Get scoring weights based on user priority."""
    weights_map = {
        "speed": {
            "speed": 0.45,
            "cost": 0.15,
            "environment": 0.10,
            "comfort": 0.15,
            "convenience": 0.15,
        },
        "environment": {
            "speed": 0.15,
            "cost": 0.10,
            "environment": 0.50,
            "comfort": 0.15,
            "convenience": 0.10,
        },
        "cost": {
            "speed": 0.20,
            "cost": 0.40,
            "environment": 0.10,
            "comfort": 0.15,
            "convenience": 0.15,
        },
        "balanced": {
            "speed": 0.25,
            "cost": 0.20,
            "environment": 0.25,
            "comfort": 0.20,
            "convenience": 0.10,
        },
    }
    return weights_map.get(priority, weights_map["balanced"])


def _build_route_recommendation(mode: str, scores: dict, priority: str) -> str:
    """Build human-readable recommendation for a route mode."""
    if mode == "darat":
        icon = "🚗"
        name = "Rute Darat"
    else:
        icon = "🚢"
        name = "Rute Kapal"
    
    composite = scores.get("composite", 0)
    
    if composite >= 8:
        rating = "Sangat Rekomendasi ⭐⭐⭐"
    elif composite >= 6.5:
        rating = "Rekomendasi ⭐⭐"
    elif composite >= 5:
        rating = "Cukup ⭐"
    else:
        rating = "Kurang Optimal"
    
    # Priority-specific note
    if priority == "speed" and scores["speed"] >= 8:
        note = "tercepat untuk perjalanan Anda"
    elif priority == "environment" and scores["environment"] >= 8:
        note = "paling ramah lingkungan"
    elif priority == "cost" and scores["cost"] >= 8:
        note = "paling ekonomis"
    else:
        note = "pilihan seimbang"
    
    return f"{icon} {rating} ({note})"


def build_decision_trace(observe, analyze, simulate, decide, act):
    """
    Build a standardized agentic trace for transparency.
    
    Args:
        observe: List of observation data points
        analyze: List of analysis insights
        simulate: List of simulation results
        decide: List of decision rationales
        act: List of action items
    
    Returns:
        Dict with standardized trace structure
    """
    return {
        "observe": observe if isinstance(observe, list) else [observe],
        "analyze": analyze if isinstance(analyze, list) else [analyze],
        "simulate": simulate if isinstance(simulate, list) else [simulate],
        "decide": decide if isinstance(decide, list) else [decide],
        "act": act if isinstance(act, list) else [act],
    }