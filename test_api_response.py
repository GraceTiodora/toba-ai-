#!/usr/bin/env python3
import json
import asyncio
from backend.core.orchestrator import handle_chat

async def test_select_destination():
    """Test select_destination flow"""
    
    # Simulate user selecting a destination
    message = "Pilih Museum Huta Bolon Simanindo"
    result = await handle_chat(
        message=message,
        lat=2.6609915,
        lng=98.9303531,
        user_id="test_user"
    )
    
    # Check if selected_destination has complete data
    selected_dest = result.get('data', {}).get('selected_destination', {})
    
    print("=== API Response Check ===")
    print(f"Message: {result.get('reply', 'No reply')[:100]}...")
    print()
    
    if selected_dest:
        print("Selected Destination Data:")
        print(f"  Name: {selected_dest.get('name')}")
        print(f"  Type: {selected_dest.get('type')}")
        print(f"  Operating Hours: {selected_dest.get('operating_hours')}")
        print(f"  Entrance Fee: {selected_dest.get('entrance_fee')}")
        print(f"  Description: {selected_dest.get('description', 'N/A')[:80]}...")
        print(f"  Best Time: {selected_dest.get('best_time')}")
        print(f"  Highlights: {selected_dest.get('highlights')}")
    else:
        print("ERROR: No selected_destination in response!")
        print(f"Available data keys: {list(result.get('data', {}).keys())}")

# Run test
asyncio.run(test_select_destination())
