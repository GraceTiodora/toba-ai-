#!/usr/bin/env python
"""
Test script for Agentic AI metrics implementation.

This script tests the multi-objective optimization metrics (C, U, E, T)
and the workflow cycle (Observe → Analyze → Simulate → Decide → Act).
"""

import sys
sys.path.insert(0, '.')

def test_metrics():
    """Test the core metrics calculations."""
    from backend.core.metrics import (
        calculate_cdi,
        calculate_ues,
        calculate_elr,
        calculate_travel_efficiency,
        calculate_multi_objective_score,
        get_default_weights_for_intent,
        format_metrics_display,
    )
    
    print("=" * 60)
    print("Testing Agentic AI Metrics")
    print("=" * 60)
    
    # Test CDI (Crowd Distribution Index)
    print("\n1. CDI (Crowd Distribution Index)")
    crowd_scores = [0.3, 0.4, 0.5, 0.6, 0.7]
    cdi = calculate_cdi(crowd_scores)
    print(f"   Crowd scores: {crowd_scores}")
    print(f"   CDI: {cdi:.3f} (higher = better distribution)")
    assert 0 <= cdi <= 1, "CDI should be between 0 and 1"
    
    # Test UES (UMKM Exposure Score)
    print("\n2. UES (UMKM Exposure Score)")
    ues = calculate_ues(umkm_count=5, umkm_exposure_scores=[0.6, 0.7, 0.8], is_underserved=True)
    print(f"   UMKM count: 5, exposure scores: [0.6, 0.7, 0.8], underserved: True")
    print(f"   UES: {ues:.3f} (higher = better UMKM impact)")
    assert 0 <= ues <= 1, "UES should be between 0 and 1"
    
    # Test ELR (Environmental Load Reduction)
    print("\n3. ELR (Environmental Load Reduction)")
    elr = calculate_elr(environmental_score=0.8, crowd_level=0.4, transport_mode="ferry")
    print(f"   Env score: 0.8, crowd: 0.4, mode: ferry")
    print(f"   ELR: {elr:.3f} (higher = more sustainable)")
    assert 0 <= elr <= 1, "ELR should be between 0 and 1"
    
    # Test Travel Efficiency
    print("\n4. Travel Efficiency (T)")
    travel_eff = calculate_travel_efficiency(duration_min=120, distance_km=50, cost_idr=50000)
    print(f"   Duration: 120min, Distance: 50km, Cost: Rp50,000")
    print(f"   Travel Efficiency: {travel_eff:.3f}")
    assert 0 <= travel_eff <= 1, "Travel efficiency should be between 0 and 1"
    
    # Test Multi-Objective Score
    print("\n5. Multi-Objective Score (C, U, E, T)")
    multi_score = calculate_multi_objective_score(
        crowd_score=0.4,
        umkm_score=0.7,
        environmental_score=0.8,
        travel_efficiency=0.6
    )
    print(f"   Input: crowd=0.4, umkm=0.7, env=0.8, travel=0.6")
    print(f"   C (Crowd Distribution): {multi_score['C']:.3f}")
    print(f"   U (UMKM Exposure):      {multi_score['U']:.3f}")
    print(f"   E (Environmental):      {multi_score['E']:.3f}")
    print(f"   T (Travel Efficiency):  {multi_score['T']:.3f}")
    print(f"   Composite Score:        {multi_score['composite']:.3f}")
    
    # Test weights for different intents
    print("\n6. Intent-Based Weight Profiles")
    for intent in ["sustainability", "route", "itinerary", "recommendation", "simulation"]:
        weights = get_default_weights_for_intent(intent)
        print(f"   {intent}: {weights}")
    
    # Test format_metrics_display
    print("\n7. Formatted Metrics Display")
    print(format_metrics_display(multi_score))
    
    print("\n" + "=" * 60)
    print("✅ All metrics tests passed!")
    print("=" * 60)


def test_simulation_agent():
    """Test the simulation agent with full workflow."""
    from backend.agents.simulation_agent import simulate_scenario
    
    print("\n" + "=" * 60)
    print("Testing Simulation Agent")
    print("=" * 60)
    
    # Run a simulation
    result = simulate_scenario(
        destination_name="Danau Toba",
        baseline_crowd=0.5,
        umkm_count=5,
        environmental_baseline=0.7,
        intent="simulation"
    )
    
    print("\n📊 Simulation Result:")
    print(f"   Observe: {result['observe']}")
    print(f"   Analyze: {result['analyze']}")
    print(f"   Scenario A: {result['simulate']['scenario_a']['name']}")
    print(f"   Scenario B: {result['simulate']['scenario_b']['name']}")
    print(f"   Recommended: {result['decide']['recommended_scenario']}")
    print(f"   Composite Score: {result['decide']['composite_score']:.3f}")
    
    print("\n🔄 Workflow Trace:")
    for phase, items in result['trace'].items():
        print(f"   {phase.upper()}:")
        for item in items:
            print(f"      • {item}")
    
    print("\n✅ Simulation agent test passed!")


def test_recommendation_agent():
    """Test the recommendation agent with sustainability focus."""
    from backend.agents.recommendation_agent import get_sustainable_recommendation
    
    print("\n" + "=" * 60)
    print("Testing Sustainable Recommendation Agent")
    print("=" * 60)
    
    recs = get_sustainable_recommendation(top_n=3)
    
    print(f"\n📍 Top {len(recs)} Sustainable Destinations:")
    for i, rec in enumerate(recs, 1):
        dest = rec.get('destination', {})
        print(f"   {i}. {dest.get('name', 'Unknown')}")
        print(f"      Score: {rec.get('composite_score', 0):.3f}")
        print(f"      Multi-objective: C={rec.get('multi_objective', {}).get('C', 0):.2f}, "
              f"U={rec.get('multi_objective', {}).get('U', 0):.2f}, "
              f"E={rec.get('multi_objective', {}).get('E', 0):.2f}, "
              f"T={rec.get('multi_objective', {}).get('T', 0):.2f}")
    
    print("\n✅ Sustainable recommendation test passed!")


if __name__ == "__main__":
    try:
        test_metrics()
        test_simulation_agent()
        test_recommendation_agent()
        print("\n" + "=" * 60)
        print("🎉 ALL TESTS PASSED!")
        print("=" * 60)
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)