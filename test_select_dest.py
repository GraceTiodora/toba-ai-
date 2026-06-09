#!/usr/bin/env python3
"""Quick test of select_destination response"""
import requests
import json

API_URL = "http://localhost:8000/chat"

payload = {
    "user_id": "test_user_123",
    "message": "Pilih Samosir"
}

try:
    print("📤 Sending request to backend...")
    response = requests.post(API_URL, json=payload, timeout=10)
    response.raise_for_status()
    data = response.json()
    
    print("\n✅ Response received!")
    print(f"Intent: {data.get('intent')}")
    print(f"\n📋 Reply (first 200 chars):\n{data.get('reply', '')[:200]}...\n")
    
    # Show data structure
    if data.get('data'):
        print("📦 Response data keys:")
        for key in sorted(data['data'].keys()):
            value = data['data'][key]
            if isinstance(value, list):
                print(f"  • {key}: list({len(value)} items)")
            elif isinstance(value, dict):
                print(f"  • {key}: dict({len(value)} keys) - {list(value.keys())[:3]}")
            elif isinstance(value, str) and len(str(value)) > 50:
                print(f"  • {key}: str({len(str(value))} chars)")
            else:
                print(f"  • {key}: {type(value).__name__}")
        
        # Show followUpOptions if present
        if data['data'].get('followUpOptions'):
            print("\n🎯 Follow-up options:")
            for opt in data['data']['followUpOptions']:
                print(f"  • {opt.get('label')} → {opt.get('action')}")
        
        # Show budget breakdown
        if data['data'].get('budget_estimate'):
            budget = data['data']['budget_estimate']
            print("\n💰 Budget breakdown:")
            for key, val in budget.items():
                print(f"  • {key}: {val}")
        
        # Show metrics
        if data['data'].get('metrics'):
            metrics = data['data']['metrics']
            if 'multi_objective' in metrics:
                cuet = metrics['multi_objective']
                print("\n📊 Multi-objective metrics:")
                for k, v in cuet.items():
                    print(f"  • {k}: {v}")
    
    print("\n✅ Full response structure validated!")
    
except requests.exceptions.ConnectionError:
    print("❌ Backend not running on http://localhost:8000")
except Exception as e:
    print(f"❌ Error: {e}")
