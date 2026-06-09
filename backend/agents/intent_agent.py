def detect_intent(message: str):
    msg = message.lower().strip()

    # Simulation / what-if intents
    if any(
        k in msg
        for k in [
            "bagaimana jika",
            "what if",
            "what-if",
            "simulasi",
            "dampaknya",
            "instead of",
            "kalau saya geser",
            "geser kunjungan",
        ]
    ):
        return "simulation"

    # Itinerary / plan
    # Only trigger itinerary when user gives an explicit duration or planning language.
    import re
    if any(k in msg for k in ["itinerary", "rencana", "plan", "jadwal", "trip plan"]) or re.search(r"\b\d+\s*(hari|malam|h|d)\b", msg):
        return "itinerary"

    # Overtourism / destination-specific recommendation prompts.
    # Example: "saya ingin pergi ke Parapat hari ini" should go to recommendation,
    # not itinerary, so the system can warn about crowd and suggest alternatives.
    if any(k in msg for k in ["hari ini", "today"]) and any(k in msg for k in ["pergi ke", "mau ke", "ingin pergi ke", "kunjungi", "visit"]):
        return "recommendation"

    # Sustainability / low-crowd / local impact intents
    if any(
        k in msg
        for k in [
            "ramah lingkungan",
            "sustainab",
            "over-tourism",
            "overtourism",
            "bantu umkm",
            "support umkm",
            "langsung membantu umkm",
            "belum ramai",
            "nggak terlalu ramai",
            "hindari tempat ramai",
        ]
    ):
        return "sustainability"

    # Nearby food / UMKM
    # Handle culinary requests before generic recommendation keywords,
    # so phrases like "tempat makan lokal" do not get misrouted.
    if any(k in msg for k in ["makan", "makanan", "restoran", "rumah makan", "kuliner", "jajanan", "umkm", "food", "cafe", "warung", "tempat makan", "makanan lokal", "cari makan"]):
        return "nearby_food"

    # Recommendation intents
    if any(k in msg for k in ["kemana", "rekomendasi", "destinasi", "tempat", "wisata", "liburan", "jalan-jalan"]):
        return "recommendation"

    # Select destination intent
    if any(k in msg for k in ["pilih", "select", "mau ke", "ke sana", "ke situ", "yang ini", "yang itu"]):
        return "select_destination"

    # Route intents
    if any(k in msg for k in ["rute", "jalan", "arah", "menuju", "cara ke", "bagaimana ke"]):
        return "route"

    # Crowd intents (real-time & keramaian)
    if any(k in msg for k in ["ramai", "sepi", "ramai sekarang", "sepi sekarang", "crowd", "keramaian", "keramaian sekarang"]):
        return "recommendation"  # routed to recommendation flow

    # Weather intents
    if any(k in msg for k in ["cuaca", "weather", "hujan", "cerah", "besok", "besok gimana", "besok bagaimana"]):
        return "recommendation"  # routed to recommendation flow

    # Impact/sustainability intents
    if any(k in msg for k in ["dampak", "sustainability", "bagaimana dampak", "impact", "lingkungan"]):
        return "sustainability"

    # Nearby hotel / accommodation
    if any(k in msg for k in ["hotel", "penginapan", "homestay", "inap", "tidur", "menginap", "booking"]):
        return "nearby_hotel"

    # Itinerary / plan (fallback)
    if any(k in msg for k in ["itinerary", "rencana", "plan", "jadwal", "hari", "trip plan"]):
        return "itinerary"

    return "general"
