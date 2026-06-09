"""
Simulation Agent for Toba AI.

This agent handles "what-if" scenario analysis, comparing different tourism
options and their impacts on crowd distribution, UMKM exposure, and environmental
sustainability. It implements the full Observe → Analyze → Simulate → Decide → Act
workflow cycle.
"""

from backend.core.metrics import (
    calculate_cdi,
    calculate_ues,
    calculate_elr,
    calculate_travel_efficiency,
    calculate_multi_objective_score,
    get_default_weights_for_intent,
)


def simulate_impact(destination):
    """
    Basic impact simulation for a destination.
    
    Args:
        destination: Dict with destination data including rating
    
    Returns:
        Dict with risk assessment and suggestion
    """
    if destination["rating"] > 4.7:
        return {
            "risk": "Overcrowding tinggi",
            "suggestion": "Alihkan wisatawan ke lokasi alternatif"
        }

    return {
        "risk": "Aman",
        "suggestion": "Cocok untuk distribusi wisata"
    }


def simulate_scenario(
    destination_name: str,
    baseline_crowd: float,
    umkm_count: int,
    environmental_baseline: float = 0.7,
    scenario_a: dict = None,
    scenario_b: dict = None,
    intent: str = "simulation"
) -> dict:
    """
    Run a full what-if simulation comparing two scenarios.
    
    This implements the complete workflow:
    1. Observe: Gather baseline conditions
    2. Analyze: Process current state
    3. Simulate: Project outcomes for each scenario
    4. Decide: Recommend best option
    5. Act: Provide actionable output
    
    Args:
        destination_name: Name of the destination
        baseline_crowd: Current crowd level (0-1)
        umkm_count: Number of UMKM in the area
        environmental_baseline: Base environmental score
        scenario_a: First scenario parameters (e.g., {"time": "Sabtu pagi", "crowd_modifier": -0.15})
        scenario_b: Second scenario parameters
        intent: User intent for weight profiling
    
    Returns:
        Dict with full simulation results including metrics and recommendation
    """
    # Default scenarios if not provided
    if scenario_a is None:
        scenario_a = {
            "name": "Sabtu Pagi (07.00-10.00)",
            "crowd_modifier": -0.15,
            "umkm_open_rate": 0.85,
            "weather_factor": 1.1,
            "travel_efficiency_bonus": 0.1
        }
    
    if scenario_b is None:
        scenario_b = {
            "name": "Minggu Siang (12.00-15.00)",
            "crowd_modifier": 0.24,
            "umkm_open_rate": 0.60,
            "weather_factor": 0.9,
            "travel_efficiency_bonus": -0.05
        }
    
    # Get weights based on intent
    weights = get_default_weights_for_intent(intent)
    
    # ===== OBSERVE PHASE =====
    observe_data = {
        "destination": destination_name,
        "baseline_crowd": baseline_crowd,
        "umkm_count": umkm_count,
        "environmental_baseline": environmental_baseline,
        "current_conditions": f"Crowd baseline: {baseline_crowd:.0%}, UMKM aktif: {umkm_count}"
    }
    
    # ===== ANALYZE PHASE =====
    analyze_data = {
        "crowd_trend": "naik" if baseline_crowd > 0.5 else "stabil",
        "umkm_utilization": min(1.0, umkm_count / 10.0),
        "environmental_pressure": "tinggi" if baseline_crowd > 0.7 else "sedang" if baseline_crowd > 0.4 else "rendah"
    }
    
    # ===== SIMULATE PHASE =====
    def evaluate_scenario(scenario):
        """Evaluate a single scenario."""
        # Calculate modified crowd level
        scenario_crowd = max(0.0, min(1.0, baseline_crowd + scenario["crowd_modifier"]))
        
        # Calculate UES for this scenario
        umkm_exposure = [scenario["umkm_open_rate"] * 0.8] * min(umkm_count, 5)
        is_underserved = umkm_count < 5
        ues = calculate_ues(umkm_count, umkm_exposure, is_underserved)
        
        # Calculate ELR
        env_score = environmental_baseline * scenario.get("weather_factor", 1.0)
        elr = calculate_elr(env_score, scenario_crowd, "multimodal")
        
        # Calculate Travel Efficiency
        base_duration = 120  # baseline 2 hours
        duration_modifier = 1.0 + scenario.get("crowd_modifier", 0) * 0.5
        duration = base_duration * duration_modifier
        cost = 50000  # baseline cost
        travel_eff = calculate_travel_efficiency(
            duration, 
            50,  # km
            cost,
            scenario["umkm_open_rate"]
        )
        
        # Calculate multi-objective score
        multi_score = calculate_multi_objective_score(
            crowd_score=scenario_crowd,
            umkm_score=ues,
            environmental_score=elr,
            travel_efficiency=travel_eff,
            weights=weights
        )
        
        return {
            "name": scenario["name"],
            "crowd_score": round(scenario_crowd, 2),
            "crowd_percent": int(scenario_crowd * 100),
            "umkm_open_rate": scenario["umkm_open_rate"],
            "ues": ues,
            "elr": elr,
            "travel_efficiency": travel_eff,
            "multi_objective": multi_score,
            "ues_delta": round(ues - 0.3, 2),  # Delta from baseline
            "elr_delta": round(elr - 0.5, 2),   # Delta from baseline
        }
    
    result_a = evaluate_scenario(scenario_a)
    result_b = evaluate_scenario(scenario_b)
    
    # ===== DECIDE PHASE =====
    # Compare composite scores
    score_a = result_a["multi_objective"]["composite"]
    score_b = result_b["multi_objective"]["composite"]
    
    if score_a > score_b:
        recommended = result_a
        not_recommended = result_b
        decision_reason = (
            f"{result_a['name']} memberikan keseimbangan lebih baik antara "
            f"keramaian ({result_a['crowd_percent']}% vs {result_b['crowd_percent']}%), "
            f"dampak UMKM (UES {result_a['ues']:.2f} vs {result_b['ues']:.2f}), "
            f"dan keberlanjutan lingkungan (ELR {result_a['elr']:.2f} vs {result_b['elr']:.2f})."
        )
    else:
        recommended = result_b
        not_recommended = result_a
        decision_reason = (
            f"{result_b['name']} memberikan keseimbangan lebih baik antara "
            f"keramaian ({result_b['crowd_percent']}% vs {result_a['crowd_percent']}%), "
            f"dampak UMKM (UES {result_b['ues']:.2f} vs {result_a['ues']:.2f}), "
            f"dan keberlanjutan lingkungan (ELR {result_b['elr']:.2f} vs {result_a['elr']:.2f})."
        )
    
    decide_data = {
        "recommended_scenario": recommended["name"],
        "composite_score": recommended["multi_objective"]["composite"],
        "reason": decision_reason,
        "comparison": {
            "scenario_a_composite": score_a,
            "scenario_b_composite": score_b,
            "difference": round(abs(score_a - score_b), 3)
        }
    }
    
    # ===== ACT PHASE =====
    act_data = {
        "action": f"Terapkan {recommended['name']} ke itinerary",
        "metrics_display": {
            "CDI": calculate_cdi([result_a["crowd_score"], result_b["crowd_score"]]),
            "UES_recommended": recommended["ues"],
            "ELR_recommended": recommended["elr"],
            "multi_objective": recommended["multi_objective"]
        }
    }
    
    return {
        "observe": observe_data,
        "analyze": analyze_data,
        "simulate": {
            "scenario_a": result_a,
            "scenario_b": result_b
        },
        "decide": decide_data,
        "act": act_data,
        "trace": {
            "observe": [observe_data["current_conditions"]],
            "analyze": [
                f"Trend keramaian: {analyze_data['crowd_trend']}",
                f"Utilisasi UMKM: {analyze_data['umkm_utilization']:.0%}",
                f"Tekanan lingkungan: {analyze_data['environmental_pressure']}"
            ],
            "simulate": [
                f"{result_a['name']}: crowd {result_a['crowd_percent']}%, UES {result_a['ues']:.2f}, ELR {result_a['elr']:.2f}",
                f"{result_b['name']}: crowd {result_b['crowd_percent']}%, UES {result_b['ues']:.2f}, ELR {result_b['elr']:.2f}"
            ],
            "decide": [{
                "selected": decide_data["recommended_scenario"],
                "reason": decide_data["reason"]
            }],
            "act": [
                act_data["action"],
                f"CDI proyeksi: {act_data['metrics_display']['CDI']:.2f}"
            ]
        }
    }


def simulate_itinerary_impact(
    destinations: list,
    constraints: dict = None
) -> dict:
    """
    Simulate the impact of an itinerary across multiple destinations.
    
    Args:
        destinations: List of destination dicts with crowd, umkm, environmental data
        constraints: User constraints (budget, interests, etc.)
    
    Returns:
        Dict with aggregated impact metrics
    """
    if not destinations:
        return {"error": "No destinations provided"}
    
    # Gather crowd scores for CDI calculation
    crowd_scores = [d.get("crowd_score", 0.5) for d in destinations]
    cdi = calculate_cdi(crowd_scores)
    
    # Aggregate UMKM impact
    total_umkm = sum(d.get("umkm_count", 0) for d in destinations)
    avg_umkm_exposure = sum(d.get("umkm_exposure", 0.5) for d in destinations) / len(destinations)
    ues = calculate_ues(total_umkm, [avg_umkm_exposure] * min(total_umkm, 5))
    
    # Average environmental impact
    avg_env = sum(d.get("environmental_score", 0.7) for d in destinations) / len(destinations)
    avg_crowd = sum(crowd_scores) / len(crowd_scores)
    elr = calculate_elr(avg_env, avg_crowd, "multimodal")
    
    # Travel efficiency (estimate based on number of stops)
    estimated_duration = len(destinations) * 90  # 90 min per stop average
    travel_eff = calculate_travel_efficiency(
        estimated_duration,
        len(destinations) * 25,  # 25 km per stop
        len(destinations) * 30000,  # 30k per stop
        0.7
    )
    
    # Multi-objective score
    weights = get_default_weights_for_intent("itinerary")
    multi_score = calculate_multi_objective_score(
        crowd_score=avg_crowd,
        umkm_score=ues,
        environmental_score=elr,
        travel_efficiency=travel_eff,
        weights=weights
    )
    
    return {
        "destinations_count": len(destinations),
        "CDI": round(cdi, 3),
        "UES": round(ues, 3),
        "ELR": round(elr, 3),
        "travel_efficiency": round(travel_eff, 3),
        "multi_objective": multi_score,
        "summary": {
            "avg_crowd": round(avg_crowd, 2),
            "total_umkm": total_umkm,
            "estimated_duration_min": estimated_duration,
            "recommendation": _generate_itinerary_recommendation(cdi, ues, elr, travel_eff)
        }
    }


def _generate_itinerary_recommendation(cdi, ues, elr, travel_eff):
    """Generate a natural language recommendation based on metrics."""
    strengths = []
    weaknesses = []
    
    if cdi > 0.7:
        strengths.append("distribusi keramaian yang baik")
    elif cdi < 0.4:
        weaknesses.append("potensi overcrowding")
    
    if ues > 0.6:
        strengths.append("dampak ekonomi UMKM yang signifikan")
    elif ues < 0.3:
        weaknesses.append("dampak UMKM terbatas")
    
    if elr > 0.7:
        strengths.append("ramah lingkungan")
    elif elr < 0.4:
        weaknesses.append("beban lingkungan tinggi")
    
    if travel_eff > 0.7:
        strengths.append("efisiensi perjalanan optimal")
    elif travel_eff < 0.4:
        weaknesses.append("waktu perjalanan kurang efisien")
    
    if strengths and weaknesses:
        return (
            f"✅ Keunggulan: {', '.join(strengths)}. "
            f"⚠️ Perlu perhatian: {', '.join(weaknesses)}."
        )
    elif strengths:
        return f"✅ Itinerary ini sangat baik dengan {', '.join(strengths)}."
    elif weaknesses:
        return f"⚠️ Perlu penyesuaian karena {', '.join(weaknesses)}."
    else:
        return "Itinerary ini seimbang di berbagai aspek."