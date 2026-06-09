#!/usr/bin/env python3
import json

with open('backend/data/destinations_detail.json') as f:
    data = json.load(f)

# Search for Aek Natonang
found = None
for dest in data:
    name_lower = dest.get('name', '').lower()
    if 'aek natonang' in name_lower:
        found = dest
        break

if found:
    print('Found Aek Natonang!')
    name = found.get('name')
    dest_type = found.get('type')
    oh = found.get('operating_hours')
    fee = found.get('entrance_fee')
    desc = found.get('description', 'N/A')
    best_time = found.get('best_time')
    highlights = found.get('highlights')
    
    print(f'  Name: {name}')
    print(f'  Type: {dest_type}')
    print(f'  Operating Hours: {oh}')
    print(f'  Entrance Fee: {fee}')
    print(f'  Description: {desc[:80]}...')
    print(f'  Best Time: {best_time}')
    print(f'  Highlights: {highlights}')
else:
    print('Aek Natonang NOT FOUND')
    # List first 10 locations
    print()
    print('First 10 locations:')
    for i, dest in enumerate(data[:10]):
        loc_name = dest.get('name')
        print(f'  {i+1}. {loc_name}')
