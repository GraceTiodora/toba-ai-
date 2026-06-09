#!/usr/bin/env python3
import json

with open('backend/data/destinations_detail.json') as f:
    dests = json.load(f)

print(f'Total destinations: {len(dests)}')
print()
print('Checking data completeness:')
missing_data = []
for i, dest in enumerate(dests):
    issues = []
    if not dest.get('operating_hours'):
        issues.append('operating_hours')
    if not dest.get('entrance_fee'):
        issues.append('entrance_fee')
    if not dest.get('description'):
        issues.append('description')
    if not dest.get('highlights'):
        issues.append('highlights')
    if not dest.get('best_time'):
        issues.append('best_time')
    
    if issues:
        missing_data.append({
            'name': dest.get('name'),
            'missing': issues
        })

if missing_data:
    print(f'Found {len(missing_data)} destinations with missing data:')
    for item in missing_data[:15]:
        print(f'  - {item["name"]}: missing {", ".join(item["missing"])}')
    if len(missing_data) > 15:
        print(f'  ... and {len(missing_data) - 15} more')
else:
    print('All 71 destinations have complete data!')

# Show sample
print()
print('Sample destination:')
sample = dests[0]
print(f'Name: {sample["name"]}')
print(f'Type: {sample["type"]}')
print(f'Operating Hours: {sample["operating_hours"]}')
print(f'Entrance Fee: {sample["entrance_fee"]}')
print(f'Description: {sample["description"][:100]}...')
print(f'Highlights: {sample["highlights"]}')
print(f'Best Time: {sample["best_time"]}')
