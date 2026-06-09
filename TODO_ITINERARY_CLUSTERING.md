# TODO - Area-based clustering itinerary (update)

- [ ] Implement clustering by location/area in `backend/agents/itinerary_rich_agent.py`
  - [ ] Choose base/accommodation area (e.g., destination.area or densest area)
  - [ ] Build clusters for candidate locations by `area` (fallback: distance if lat/lng available)
  - [ ] Assign clusters to `day_1..day_N` in order of travel efficiency (base day stays at accommodation area)
  - [ ] Generate per-day schedule from the assigned cluster only (no cross-day mixing)
  - [ ] Meal/UMKM suggestions should use nearby to each activity (cluster-based), not global list
- [ ] Update rich_text section to include:
  - [ ] 🗺️ STRATEGI PERJALANAN (Base Area, minim perpindahan)
  - [ ] 📅 HARI 1..N with base/transfer info
- [ ] Test:
  - [ ] itinerary 3D2N with area=Samosir, avoid_crowd=true, support_umkm=true
  - [ ] verify output shows base/cluster and less random movement

