"""
Recommendation Agent for Toba AI.

This agent provides multi-factor scored recommendations for destinations
around Danau Toba, incorporating crowd levels, weather, accessibility,
and distance considerations. It integrates with the multi-objective
optimization framework (C, U, E, T).
"""

import math
from backend.services.location_service import get_locations
from backend.agents.weather_agent import get_weather, score_weather_for_destination
from backend.agents.crowd_agent import estimate_crowd
from backend.core.metrics import (
    calculate_cdi,
    calculate_ues,
    calculate_elr,
    calculate_multi_objective_score,
    get_default_weights_for_intent,
)


def haversine_distance(lat1, lng1, lat2, lng2):
    """Calculate distance in km between two coordinates."""
    R = 6371  # Earth radius in km
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)

    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlng / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c


def normalize_value(value, min_val, max_val):
    """Normalize a value to 0-1 range."""
    if max_val == min_val:
        return 0.5
    return (value - min_val) / (max_val - min_val)


def get_recommendation(user_lat=None, user_lng=None, consider_distance=False, top_n=5):
    """
    Get multi-factor scored recommendations.

    Scoring weights:
    - rating: 0.3
    - distance: 0.2 (closer is better) — ONLY if consider_distance=True
    - weather_fit: 0.2
    - crowd: 0.2 (less crowded is better, but not empty)
    - accessibility: 0.1

    Args:
        consider_distance: If True, use user_lat/lng to bias toward nearby places.
                          If False, treat all locations equally in terms of distance.
    """
    data = get_locations()

    if not data:
        return []

    # Gather weather and crowd data for all locations
    scored_destinations = []

    for dest in data:
        name = dest["name"]
        dest_type = dest.get("type", "nature")
        area = dest.get("area")
        baseline_crowd = dest.get("baseline_crowd", 0.5)
        accessibility = dest.get("accessibility", 0.5)
        rating = dest.get("rating", 0)

        # Get weather data
        weather = get_weather(name, area)
        weather_fit = score_weather_for_destination(weather, dest_type)

        # Get crowd data
        crowd = estimate_crowd(name, baseline_crowd)
        crowd_score = crowd["score"]

        # Calculate distance score ONLY if user explicitly wants nearby places
        distance_score = 0.5  # Default neutral score (no distance bias)
        if consider_distance and user_lat is not None and user_lng is not None:
            dest_lat = dest.get("lat")
            dest_lng = dest.get("lng")
            if dest_lat is not None and dest_lng is not None:
                distance_km = haversine_distance(user_lat, user_lng, dest_lat, dest_lng)
                # Convert distance to score: closer = higher score
                # Using exponential decay: score = exp(-distance/50)
                distance_score = math.exp(-distance_km / 50)

        scored_destinations.append({
            "destination": dest,
            "weather": weather,
            "crowd": crowd,
            "rating": rating,
            "weather_fit": weather_fit,
            "crowd_score": crowd_score,
            "distance_score": distance_score,
            "accessibility": accessibility
        })

    # Normalize metrics across all destinations
    ratings = [s["rating"] for s in scored_destinations]
    min_rating, max_rating = min(ratings), max(ratings)

    weather_fits = [s["weather_fit"] for s in scored_destinations]
    min_weather, max_weather = min(weather_fits), max(weather_fits)

    crowd_scores = [s["crowd_score"] for s in scored_destinations]
    min_crowd, max_crowd = min(crowd_scores), max(crowd_scores)

    accessibilities = [s["accessibility"] for s in scored_destinations]
    min_access, max_access = min(accessibilities), max(accessibilities)

    # Calculate final composite score
    WEIGHTS = {
        "rating": 0.3,
        "distance": 0.2,
        "weather_fit": 0.2,
        "crowd": 0.2,
        "accessibility": 0.1
    }

    for s in scored_destinations:
        norm_rating = normalize_value(s["rating"], min_rating, max_rating)
        norm_weather = normalize_value(s["weather_fit"], min_weather, max_weather)
        # For crowd: we want moderate crowds (not too empty, not too full)
        # Ideal crowd score is around 0.4-0.6
        crowd_val = s["crowd_score"]
        norm_crowd = 1.0 - abs(crowd_val - 0.5) * 2  # Peak at 0.5, decreases toward 0 or 1
        norm_access = normalize_value(s["accessibility"], min_access, max_access)

        composite_score = (
            norm_rating * WEIGHTS["rating"] +
            s["distance_score"] * WEIGHTS["distance"] +
            norm_weather * WEIGHTS["weather_fit"] +
            norm_crowd * WEIGHTS["crowd"] +
            norm_access * WEIGHTS["accessibility"]
        )

        s["composite_score"] = round(composite_score, 3)

        # Generate explanation
        reasons = []
        if norm_rating > 0.7:
            reasons.append(f"Rating tinggi ({s['rating']})")
        if consider_distance and s["distance_score"] > 0.7:
            reasons.append("Dekat dari lokasi Anda")
        if norm_weather > 0.7:
            reasons.append(f"Cuaca {s['weather']['condition']} cocok untuk {s['destination']['type']}")
        if 0.4 <= crowd_val <= 0.6:
            reasons.append("Tingkat keramaian nyaman")
        elif crowd_val < 0.4:
            reasons.append("Tidak terlalu ramai")
        if norm_access > 0.7:
            reasons.append("Mudah diakses")

        s["explanation"] = "; ".join(reasons) if reasons else "Destinasi menarik dengan kondisi saat ini"

    # Sort by composite score descending
    scored_destinations.sort(key=lambda x: x["composite_score"], reverse=True)

    # Return top N
    return scored_destinations[:top_n]


def get_sustainable_recommendation(user_lat=None, user_lng=None, top_n=5):
    """
    Get recommendations prioritizing sustainability (low crowd, high UMKM impact).
    
    This variant uses weights optimized for sustainability focus:
    - Crowd (low): 0.35
    - UMKM potential: 0.30
    - Environmental: 0.20
    - Rating: 0.15
    
    Returns destinations with full C, U, E, T metrics.
    """
    data = get_locations()
    
    if not data:
        return []
    
    scored_destinations = []
    
    for dest in data:
        name = dest["name"]
        area = dest.get("area")
        baseline_crowd = dest.get("baseline_crowd", 0.5)
        rating = dest.get("rating", 0)
        
        # Get crowd data - prefer low crowd for sustainability
        crowd = estimate_crowd(name, baseline_crowd)
        crowd_score = crowd["score"]
        
        # For sustainability: low crowd is better
        # Invert crowd score so lower crowd = higher score
        low_crowd_score = 1.0 - crowd_score
        
        # Estimate UMKM potential (based on area and type)
        umkm_potential = _estimate_umkm_potential(dest)
        
        # Environmental score (based on type and baseline)
        env_score = _estimate_environmental_score(dest, crowd_score)
        
        # Travel efficiency (based on accessibility and distance if provided)
        accessibility = dest.get("accessibility", 0.5)
        distance_score = 0.5
        if user_lat is not None and user_lng is not None:
            dest_lat = dest.get("lat")
            dest_lng = dest.get("lng")
            if dest_lat is not None and dest_lng is not None:
                distance_km = haversine_distance(user_lat, user_lng, dest_lat, dest_lng)
                distance_score = math.exp(-distance_km / 50)
        
        travel_eff = (accessibility + distance_score) / 2.0
        
        # Calculate multi-objective score with sustainability weights
        weights = {
            "crowd": 0.35,
            "umkm": 0.30,
            "environmental": 0.20,
            "travel": 0.15
        }
        
        multi_score = calculate_multi_objective_score(
            crowd_score=crowd_score,
            umkm_score=umkm_potential,
            environmental_score=env_score,
            travel_efficiency=travel_eff,
            weights=weights
        )
        
        scored_destinations.append({
            "destination": dest,
            "weather": get_weather(name, area),
            "crowd": crowd,
            "crowd_score": crowd_score,
            "umkm_potential": umkm_potential,
            "environmental_score": env_score,
            "travel_efficiency": travel_eff,
            "multi_objective": multi_score,
            "composite_score": multi_score["composite"],
            "rating": rating,
        })
    
    # Sort by composite score descending
    scored_destinations.sort(key=lambda x: x["composite_score"], reverse=True)
    
    return scored_destinations[:top_n]


def _estimate_umkm_potential(dest):
    """Estimate UMKM potential for a destination."""
    dest_type = dest.get("type", "nature")
    rating = dest.get("rating", 3.0)
    
    # Lower rated and less popular places often need more UMKM support
    base_potential = 1.0 - (rating - 3.0) / 2.0  # Normalize: 3-5 rating -> 1.0-0.0
    
    # Certain types have higher UMKM potential
    type_multipliers = {
        "cultural": 1.3,
        "village": 1.4,
        "craft": 1.5,
        "nature": 1.1,
        "viewpoint": 0.9,
        "religious": 1.2,
    }
    
    multiplier = type_multipliers.get(dest_type, 1.0)
    
    return min(1.0, base_potential * multiplier)


def _estimate_environmental_score(dest, crowd_score):
    """Estimate environmental sustainability score."""
    dest_type = dest.get("type", "nature")
    
    # Base environmental score by type
    type_scores = {
        "nature": 0.8,
        "viewpoint": 0.7,
        "cultural": 0.75,
        "village": 0.85,
        "religious": 0.7,
        "craft": 0.8,
    }
    
    base_score = type_scores.get(dest_type, 0.6)
    
    # Crowd penalty (overcrowding damages environment)
    crowd_penalty = max(0, crowd_score - 0.6) * 0.3
    
    return max(0.2, base_score - crowd_penalty)


def calculate_destination_metrics(destination_data):
    """
    Calculate full C, U, E, T metrics for a single destination.
    
    Args:
        destination_data: Dict with destination info including crowd, umkm, etc.
    
    Returns:
        Dict with CDI, UES, ELR, Travel Efficiency, and composite score
    """
    crowd_score = destination_data.get("crowd_score", 0.5)
    umkm_score = destination_data.get("umkm_potential", 0.5)
    env_score = destination_data.get("environmental_score", 0.7)
    travel_eff = destination_data.get("travel_efficiency", 0.5)
    
    # Calculate individual metrics
    cdi = calculate_cdi([crowd_score])
    ues = calculate_ues(
        destination_data.get("umkm_count", 3),
        [umkm_score],
        destination_data.get("is_underserved", False)
    )
    elr = calculate_elr(env_score, crowd_score, "multimodal")
    
    # Multi-objective score
    multi_score = calculate_multi_objective_score(
        crowd_score=crowd_score,
        umkm_score=umkm_score,
        environmental_score=env_score,
        travel_efficiency=travel_eff
    )
    
    return {
        "CDI": cdi,
        "UES": ues,
        "ELR": elr,
        "travel_efficiency": travel_eff,
        "multi_objective": multi_score
    }