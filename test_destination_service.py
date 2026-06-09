#!/usr/bin/env python3
from backend.services.destination_service import get_destination_detail

test_names = ['Museum Huta Bolon Simanindo', 'Batak King Grave', 'Toga sinaga']
for name in test_names:
    result = get_destination_detail(name)
    if result:
        oh = result.get('operating_hours')
        fee = result.get('entrance_fee')
        adult_price = fee['adult'] if fee else 'N/A'
        print(f'OK: {name}')
        print(f'    Hours: {oh}')
        print(f'    Fee: Rp {adult_price}')
        print()
    else:
        print(f'NOT FOUND: {name}')
        print()
