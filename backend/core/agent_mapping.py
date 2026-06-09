"""Central prompt-to-agent mapping for Toba AI.

This keeps the workflow visible to the backend and makes it easy to return
agent flow metadata alongside chat responses.
"""


def _flow(primary, secondary=None):
    return {
        "primary": primary,
        "secondary": secondary or [],
    }


def get_agent_flow(intent: str, message: str = "") -> dict:
    msg = (message or "").lower()

    if intent == "recommendation":
        return _flow(
            ["Intent Agent", "Recommendation Agent", "Decision Agent"],
            ["Crowd Agent", "Weather Agent", "Personalization Agent"],
        )

    if intent == "select_destination":
        return _flow(
            ["Intent Agent", "Memory Agent", "Weather Agent", "Crowd Agent"],
            ["Recommendation Agent", "Decision Agent"],
        )

    if intent == "route":
        route_secondary = ["Crowd Agent", "Weather Agent", "Decision Agent"]
        if any(k in msg for k in ["kapal", "ferry", "pelabuhan", "dermaga", "laut", "perahu"]):
            route_secondary.insert(0, "Ferry Route Service")
        return _flow(
            ["Intent Agent", "Route Agent"],
            route_secondary,
        )

    if intent == "nearby_food":
        return _flow(
            ["Intent Agent", "UMKM Agent"],
            ["Route Agent", "Personalization Agent", "Decision Agent"],
        )

    if intent == "nearby_hotel":
        return _flow(
            ["Intent Agent", "Booking Agent"],
            ["Route Agent", "Decision Agent"],
        )

    if intent == "itinerary":
        return _flow(
            ["Intent Agent", "Planner Agent"],
            ["Recommendation Agent", "Route Agent", "Decision Agent", "Personalization Agent", "Memory Agent"],
        )

    if any(k in msg for k in ["bagaimana jika", "what if", "jika", "dampaknya", "simulasi"]):
        return _flow(
            ["Intent Agent", "Simulation Agent"],
            ["Crowd Agent", "Weather Agent", "UMKM Agent", "Decision Agent"],
        )

    if any(k in msg for k in ["ramai", "sepi", "crowd", "keramaian"]):
        return _flow(
            ["Intent Agent", "Crowd Agent"],
            ["Recommendation Agent", "Decision Agent"],
        )

    if any(k in msg for k in ["cuaca", "weather", "hujan", "cerah", "besok"]):
        return _flow(
            ["Intent Agent", "Weather Agent"],
            ["Recommendation Agent", "Decision Agent"],
        )

    if any(k in msg for k in ["umkm", "oleh-oleh", "kuliner", "makan", "makanan", "restoran", "cafe"]):
        return _flow(
            ["Intent Agent", "UMKM Agent"],
            ["Recommendation Agent", "Route Agent", "Decision Agent"],
        )

    return _flow(["Intent Agent"], ["Orchestrator"])
