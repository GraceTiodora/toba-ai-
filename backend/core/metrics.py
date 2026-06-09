"""
Multi-Objective Optimization Metrics for Toba AI.

This module implements the core metrics for evaluating tourism recommendations
based on the Agentic AI architecture:

- CDI (Crowd Distribution Index): Measures how well tourism is distributed
- UES (UMKM Exposure Score): Measures economic impact on local businesses  
- ELR (Environmental Load Reduction): Measures environmental sustainability
- Travel Efficiency (T): Measures time and convenience optimization

These metrics align with the multi-objective optimization framework (C, U, E, T)
as specified in the project documentation.
"""

from typing import Dict, List, Optional
from datetime import datetime


def calculate_cdi(crowd_scores: List[float], weights: Optional[List[float]] = None) -> float:
    """
    Calculate Crowd Distribution Index (CDI).
    
    CDI measures how evenly tourism is distributed across destinations.
    Higher CDI = better distribution (less overcrowding at popular spots).
    
    Args:
        crowd_scores: List of crowd scores (0-1) for each destination
        weights: Optional weights for each destination (default: equal)
    
    Returns:
        CDI score between 0.0 and 1.0 (higher is better)
    """
    if not crowd_scores:
        return 0.5
    
    n = len(crowd_scores)
    if weights is None:
        weights = [1.0 / n] * n
    
    # CDI is higher when crowd scores are more evenly distributed
    # We want to avoid very high scores (>0.7) at any single destination
    penalty = 0.0
    for score in crowd_scores:
        if score > 0.7:
            # Penalty for overcrowding
            penalty += (score - 0.7) * 0.5
    
    # Base CDI from inverse of average crowd
    avg_crowd = sum(s * w for s, w in zip(crowd_scores, weights))
    base_cdi = 1.0 - avg_crowd * 0.5  # Higher when crowd is lower
    
    # Apply penalty
    cdi = max(0.0, min(1.0, base_cdi - penalty))
    return round(cdi, 3)


def calculate_ues(
    umkm_count: int,
    umkm_exposure_scores: List[float],
    is_underserved: bool = False
) -> float:
    """
    Calculate UMKM Exposure Score (UES).
    
    UES measures the economic impact on local MSMEs (UMKM).
    Higher UES = better support for local businesses, especially underserved ones.
    
    Args:
        umkm_count: Number of UMKM in the area
        umkm_exposure_scores: List of exposure scores for each UMKM (0-1)
        is_underserved: Whether the area is underserved by tourism
    
    Returns:
        UES score between 0.0 and 1.0 (higher is better)
    """
    if not umkm_exposure_scores:
        # Base score from count alone
        base_score = min(1.0, umkm_count / 10.0)
        return round(base_score, 3)
    
    # Average exposure score
    avg_exposure = sum(umkm_exposure_scores) / len(umkm_exposure_scores)
    
    # Underserved areas get a boost (prioritizing economic distribution)
    underserved_multiplier = 1.3 if is_underserved else 1.0
    
    # Count factor (more UMKM = more potential impact)
    count_factor = min(1.0, umkm_count / 5.0)
    
    ues = avg_exposure * count_factor * underserved_multiplier
    return round(min(1.0, ues), 3)


def calculate_elr(
    environmental_score: float,
    crowd_level: float,
    transport_mode: str = "driving"
) -> float:
    """
    Calculate Environmental Load Reduction (ELR).
    
    ELR measures the environmental sustainability of a tourism option.
    Higher ELR = lower environmental impact.
    
    Args:
        environmental_score: Base environmental score (0-1, higher is better)
        crowd_level: Crowd level (0-1, higher = more crowded)
        transport_mode: "driving", "ferry", or "multimodal"
    
    Returns:
        ELR score between 0.0 and 1.0 (higher is better)
    """
    # Transport mode impact
    transport_factors = {
        "driving": 0.7,      # Higher emissions
        "ferry": 0.9,        # Lower emissions per passenger
        "multimodal": 0.85,  # Balanced
        "walking": 1.0,      # Zero emissions
    }
    
    transport_factor = transport_factors.get(transport_mode, 0.8)
    
    # Crowd impact (overcrowding damages environment)
    crowd_penalty = max(0, crowd_level - 0.6) * 0.3
    
    elr = environmental_score * transport_factor - crowd_penalty
    return round(max(0.0, min(1.0, elr)), 3)


def calculate_travel_efficiency(
    duration_min: float,
    distance_km: float,
    cost_idr: float,
    convenience_score: float = 0.5
) -> float:
    """
    Calculate Travel Efficiency score (T).
    
    T measures the overall efficiency of a travel option.
    Higher T = more efficient (faster, cheaper, more convenient).
    
    Args:
        duration_min: Travel duration in minutes
        distance_km: Travel distance in km
        cost_idr: Travel cost in IDR
        convenience_score: Base convenience score (0-1)
    
    Returns:
        Travel Efficiency score between 0.0 and 1.0 (higher is better)
    """
    # Normalize duration (assume 4 hours = baseline max)
    duration_score = max(0, 1.0 - (duration_min / 240.0))
    
    # Normalize cost (assume 200k = baseline max)
    cost_score = max(0, 1.0 - (cost_idr / 200000.0))
    
    # Weighted combination
    efficiency = (
        duration_score * 0.4 +
        cost_score * 0.3 +
        convenience_score * 0.3
    )
    
    return round(max(0.0, min(1.0, efficiency)), 3)


def calculate_multi_objective_score(
    crowd_score: float,
    umkm_score: float,
    environmental_score: float,
    travel_efficiency: float,
    weights: Optional[Dict[str, float]] = None
) -> Dict[str, float]:
    """
    Calculate the combined multi-objective optimization score.
    
    This implements the (C, U, E, T) framework where:
    - C (Crowd): Lower crowd is generally better for distribution
    - U (UMKM): Higher UMKM exposure is better
    - E (Environmental): Lower environmental impact is better
    - T (Travel): Higher efficiency is better
    
    Args:
        crowd_score: Crowd level (0-1, lower is better for distribution)
        umkm_score: UMKM exposure score (0-1, higher is better)
        environmental_score: Environmental score (0-1, higher is better)
        travel_efficiency: Travel efficiency (0-1, higher is better)
        weights: Custom weights for each objective (default: balanced)
    
    Returns:
        Dict with individual scores and composite score
    """
    if weights is None:
        weights = {
            "crowd": 0.25,
            "umkm": 0.25,
            "environmental": 0.25,
            "travel": 0.25
        }
    
    # For crowd: invert so higher is better (less crowded = better)
    crowd_benefit = 1.0 - crowd_score
    
    composite = (
        crowd_benefit * weights["crowd"] +
        umkm_score * weights["umkm"] +
        environmental_score * weights["environmental"] +
        travel_efficiency * weights["travel"]
    )
    
    return {
        "C": round(crowd_benefit, 3),
        "U": round(umkm_score, 3),
        "E": round(environmental_score, 3),
        "T": round(travel_efficiency, 3),
        "composite": round(max(0.0, min(1.0, composite)), 3)
    }


def get_default_weights_for_intent(intent: str) -> Dict[str, float]:
    """
    Get default weights for different user intents.
    
    Different types of queries should prioritize different objectives:
    - Sustainability queries: prioritize E and U
    - Route queries: prioritize T
    - Recommendation queries: balanced
    """
    weight_profiles = {
        "sustainability": {
            "crowd": 0.20,
            "umkm": 0.30,
            "environmental": 0.30,
            "travel": 0.20
        },
        "route": {
            "crowd": 0.15,
            "umkm": 0.15,
            "environmental": 0.20,
            "travel": 0.50
        },
        "itinerary": {
            "crowd": 0.25,
            "umkm": 0.25,
            "environmental": 0.25,
            "travel": 0.25
        },
        "recommendation": {
            "crowd": 0.25,
            "umkm": 0.25,
            "environmental": 0.25,
            "travel": 0.25
        },
        "simulation": {
            "crowd": 0.30,
            "umkm": 0.25,
            "environmental": 0.25,
            "travel": 0.20
        }
    }
    
    return weight_profiles.get(intent, weight_profiles["recommendation"])


def format_metrics_display(metrics: Dict[str, float]) -> str:
    """
    Format metrics for display in the UI.
    
    Returns a formatted string showing the C, U, E, T scores.
    """
    lines = [
        f"⚖️ Skor Optimasi Multi-Objektif:",
        f"   C (Crowd Distribution): {metrics.get('C', 0):.2f}",
        f"   U (UMKM Exposure):      {metrics.get('U', 0):.2f}",
        f"   E (Environmental):      {metrics.get('E', 0):.2f}",
        f"   T (Travel Efficiency):  {metrics.get('T', 0):.2f}",
        f"   ─────────────────────",
        f"   Composite Score:        {metrics.get('composite', 0):.2f}"
    ]
    return "\n".join(lines)