# backend/agents/planner_agent.py


def plan_trip(destination, constraints=None):
    """Build an itinerary.

    Current implementation was previously a static 3-day template.
    This version adds lightweight adaptation using:
    - duration / nights (from constraints)
    - budget (roughly) and interests (nature/culture/culinary)

    Note: still heuristic (not full simulation), but it should make the
    itinerary respond more to user input like "3 hari 2 malam, budget ...".
    """

    if not destination:
        return {"error": "Destinasi kosong, ga bisa bikin plan"}

    constraints = constraints or {}

    name = destination.get("name", "Unknown")
    interests = constraints.get("interests") or []
    budget = constraints.get("budget")
    nights = constraints.get("nights")
    duration = constraints.get("duration")

    # Parse duration -> days. Default to 3 days to match existing UI.
    days = 3
    if isinstance(duration, int) and duration > 0:
        days = duration

    # If user provides nights but no duration, approximate days = nights + 1
    if (isinstance(nights, int) and nights >= 1) and not (isinstance(duration, int) and duration > 0):
        days = nights + 1

    # Build day templates based on interests
    # Map normalized interest keys to activity labels
    interest_map = {
        "nature": "trekking spot & view",
        "culture": "spot budaya & galeri",
        "culinary": "kuliner lokal & pasar",
        "photogenic": "spot foto & sunset",
        "romantic": "spot romantis & chill",
        "family": "aktivitas ramah keluarga",
        "general": "eksplor area utama",
    }

    preferred_activity = interest_map.get(interests[0], None) if interests else None

    # Budget heuristic: rough per-day allocation to decide intensity
    # If budget exists, tag plan with "hemat" vs "nyaman"
    budget_tag = "nyaman" if isinstance(budget, int) and budget >= 2_000_000 else "hemat"

    # Construct itinerary with exactly `days` entries.
    plan = {}
    for day in range(1, days + 1):
        if day == 1:
            plan[f"day_{day}"] = (
                f"Berangkat ke {name}, check-in, lalu eksplor area utama ({budget_tag})"
                + (f" dan fokus: {preferred_activity}" if preferred_activity else "")
            )
        elif day == days:
            plan[f"day_{day}"] = f"Kuliner lokal + oleh-oleh di sekitar {name}, lalu persiapan pulang ({budget_tag})"
        else:
            # Middle days: mix of nature/culture/culinary depending interests
            if preferred_activity:
                plan[f"day_{day}"] = (
                    f"Hari {day}: sesi {preferred_activity} di {name}"
                    f" + waktu luang santai ({budget_tag})"
                )
            else:
                plan[f"day_{day}"] = (
                    f"Hari {day}: jelajahi spot populer di {name}"
                    f" + istirahat secukupnya ({budget_tag})"
                )

    return plan


