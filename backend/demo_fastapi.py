from fastapi import FastAPI
from fastapi.responses import JSONResponse
import json
import os

app = FastAPI()
BASE_DIR = os.path.dirname(__file__)
DATA_PATH = os.path.join(BASE_DIR, "data", "destinations_demo.json")
PROMPT_DIR = os.path.join(BASE_DIR, "prompt_templates")
PROMPT_PATH = os.path.join(PROMPT_DIR, "decision_agent_prompt.txt")


def load_data():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _weather_label(weather: str) -> str:
    weather = (weather or "").strip().lower()
    if not weather:
        return "cuaca tidak diketahui"
    return weather


def _crowd_color(crowd: int) -> str:
    if crowd >= 80:
        return "red"
    if crowd >= 50:
        return "yellow"
    return "green"


def analyze_destination(name: str):
    data = load_data()
    dest = next((d for d in data if d["name"].lower() == name.lower()), None)
    if not dest:
        return None

    crowd = int(dest.get("crowd", 0))
    weather = dest.get("weather", "clear")
    umkm = int(dest.get("umkm", 0))

    reasons = []
    if crowd > 80:
        reasons.append("Crowd density tinggi")
    if weather and "rain" in weather.lower():
        reasons.append("Cuaca kurang optimal")
    if umkm >= 70:
        reasons.append("UMKM aktif di area")

    others = [d for d in data if d["name"].lower() != dest["name"].lower()]
    candidates = sorted(others, key=lambda x: (x.get("crowd", 100), x.get("travel_time_min", 999)))
    recommendation = dest["name"]
    alternative = None
    if crowd > 80 and candidates:
        alternative = candidates[0]
        recommendation = alternative["name"]

    crowd_alert = None
    if crowd > 80:
        crowd_alert = f"{dest['name']} sedang mengalami tingkat kepadatan wisatawan tinggi."

    ai_analysis = {
        "Crowd Agent": f"{dest['name']} sedang mengalami kepadatan {crowd}%.",
        "Weather Agent": f"Cuaca terdeteksi: {weather}.",
        "Routing Agent": f"Estimasi waktu perjalanan sekitar {dest.get('travel_time', 'N/A')}.",
        "Decision Agent": "Mencari alternatif destinasi dengan pengalaman serupa namun lebih rendah kepadatan.",
    }

    alternatives = []
    for d in [dest] + candidates:
        alternatives.append(
            {
                "name": d["name"],
                "crowd": int(d.get("crowd", 0)),
                "weather": d.get("weather", "unknown"),
                "travel_time": d.get("travel_time", "unknown"),
            }
        )

    confidence = 75
    if crowd > 80:
        confidence += 10
    if weather and "rain" in weather.lower():
        confidence += 5
    if umkm >= 70:
        confidence += 5

    ai_decision_card = f"{recommendation} lebih optimal untuk dikunjungi hari ini berdasarkan crowd density, cuaca, dan efisiensi perjalanan."

    return {
        "status": "ok",
        "name": dest["name"],
        "crowd": crowd,
        "weather": weather,
        "crowd_alert": crowd_alert,
        "ai_analysis": ai_analysis,
        "decision_agent": ai_analysis["Decision Agent"],
        "recommendation": recommendation,
        "alternative": alternative["name"] if alternative else None,
        "reasons": reasons,
        "alternatives": alternatives,
        "ai_decision_card": ai_decision_card,
        "confidence": min(confidence, 95),
        "heat_value": crowd,
    }


@app.get("/demo/destinations")
async def get_destinations():
    return load_data()


@app.get("/demo/recommend/{name}")
async def recommend(name: str):
    resp = analyze_destination(name)
    if resp is None:
        return JSONResponse({"error": "destination not found"}, status_code=404)
    return resp


@app.get("/demo/recommend_narrative/{name}")
async def recommend_narrative(name: str):
    resp = analyze_destination(name)
    if resp is None:
        return JSONResponse({"error": "destination not found"}, status_code=404)

    template = None
    try:
        if os.path.exists(PROMPT_PATH):
            with open(PROMPT_PATH, "r", encoding="utf-8") as f:
                template = f.read()
    except Exception:
        template = None

    reasons_text = ", ".join(resp.get("reasons", [])) if resp.get("reasons") else "tidak ada isu signifikan"
    narrative = (
        f"Pengguna ingin mengunjungi {resp['name']} hari ini. {resp.get('crowd_alert','') or ''} "
        f"Analisis singkat: {reasons_text}. Sistem merekomendasikan {resp['recommendation']} sebagai alternatif karena crowd lebih rendah dan waktu perjalanan lebih efisien."
    )

    return {**resp, "narrative": narrative, "prompt_template_used": bool(template)}


@app.get("/demo/recommend_demo/{name}")
async def recommend_demo(name: str):
    resp = analyze_destination(name)
    if resp is None:
        return JSONResponse({"error": "destination not found"}, status_code=404)

    dest_name = resp["name"]
    alternatives = resp.get("alternatives", [])
    top_alt = alternatives[1] if len(alternatives) > 1 else None

    crowd = int(resp.get("crowd", 0))
    crowd_alt = int(top_alt.get("crowd", 0)) if top_alt else None

    ai_analysis_text = {
        "Crowd Agent": f"{dest_name} sedang mengalami kepadatan tinggi." if crowd >= 80 else f"{dest_name} masih cukup nyaman untuk dikunjungi.",
        "Weather Agent": f"Cuaca { _weather_label(resp.get('weather')) } terdeteksi.",
        "Routing Agent": f"Estimasi waktu perjalanan sekitar {resp.get('alternatives', [{}])[0].get('travel_time', 'N/A')}.",
        "Decision Agent": "Mencari alternatif destinasi dengan pengalaman serupa namun lebih rendah kepadatan.",
    }

    formatted_reasons = []
    if crowd >= 80:
        formatted_reasons.append(f"• Crowd density lebih tinggi di {dest_name} ({crowd}%)")
        if top_alt and crowd_alt is not None:
            formatted_reasons.append(f"• Crowd density lebih rendah di {top_alt['name']} ({crowd_alt}%)")
    else:
        formatted_reasons.append(f"• {dest_name} belum menunjukkan kepadatan tinggi ({crowd}%)")

    formatted_reasons.append(f"• Cuaca: {resp.get('weather')}")
    if top_alt:
        formatted_reasons.append(f"• Waktu perjalanan alternatif: {top_alt.get('travel_time')}")
    formatted_reasons.append("• Membantu distribusi wisatawan dan UMKM lokal")

    table = []
    for a in alternatives:
        crowd_val = int(a.get("crowd", 0))
        emoji = "🔴" if crowd_val >= 80 else "🟡" if crowd_val >= 50 else "🟢"
        table.append(
            {
                "name": a.get("name"),
                "crowd": f"{crowd_val}% {emoji}",
                "weather": a.get("weather"),
                "travel_time": a.get("travel_time"),
            }
        )

    map_colors = {a["name"]: _crowd_color(int(a["crowd"])) for a in alternatives}

    demo_card = {
        "selected_destination": dest_name,
        "recommendation": resp.get("recommendation"),
        "crowd_alert": resp.get("crowd_alert"),
        "ai_analysis": ai_analysis_text,
        "ai_recommendation_text": (
            f"Kami merekomendasikan {resp.get('recommendation')} sebagai alternatif wisata hari ini."
            if resp.get("recommendation") != dest_name
            else f"{dest_name} masih layak dikunjungi hari ini."
        ),
        "formatted_reasons": formatted_reasons,
        "alternatives_table": table,
        "map_colors": map_colors,
        "ai_decision_card": resp.get("ai_decision_card"),
        "script": (
            f"Pada skenario ini, pengguna ingin mengunjungi {dest_name}. {resp.get('crowd_alert','')} "
            f"Toba AI kemudian menganalisis alternatif destinasi dan merekomendasikan {resp.get('recommendation')} "
            f"sebagai opsi yang lebih nyaman serta membantu pemerataan distribusi wisatawan dan UMKM lokal."
        ),
        "narrative": resp.get("narrative"),
        "confidence": resp.get("confidence"),
    }

    return demo_card


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.demo_fastapi:app", host="127.0.0.1", port=8000, reload=True)
