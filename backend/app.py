from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import asyncio
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.core.orchestrator import handle_chat

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {"message": "Toba AI Backend Running"}


@app.post("/chat")
async def chat(payload: dict):
    message = payload.get("message", "")
    lat = payload.get("lat")
    lng = payload.get("lng")
    user_id = payload.get("user_id", "default_user")
    selected_destination = payload.get("selected_destination")
    mobile_data = payload.get("mobile_data")

    try:
        # Guard: avoid hanging forever due to slow external calls/agents.
        # Timeout perlu cukup besar supaya flow rekomendasi/route tidak keburu batal.
        result = await asyncio.wait_for(
            handle_chat(
                message,
                lat=lat,
                lng=lng,
                user_id=user_id,
                selected_destination=selected_destination,
                mobile_data=mobile_data,
            ),
            timeout=20,
        )
        return result
    except asyncio.TimeoutError:
        return {
            "intent": "unknown",
            "reply": "⚠️ Server sedang sibuk (timeout). Coba ulangi beberapa saat lagi.",
            "data": {},
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {
            "intent": "error",
            "reply": "Terjadi kesalahan pada sistem. Coba lagi."
                     + f" ({type(e).__name__}: {str(e)})",
            "data": {},
        }


# STREAMING VERSION
@app.post("/chat-stream")
async def chat_stream(payload: dict):

    async def generate():
        message = payload.get("message", "")
        lat = payload.get("lat")
        lng = payload.get("lng")
        user_id = payload.get("user_id", "default_user")
        selected_destination = payload.get("selected_destination")
        mobile_data = payload.get("mobile_data")

        result = await handle_chat(
            message,
            lat=lat,
            lng=lng,
            user_id=user_id,
            selected_destination=selected_destination,
            mobile_data=mobile_data
        )
        text = result["reply"]

        # streaming per word + delay
        for word in text.split():
            yield word + " "
            await asyncio.sleep(0.03)  # biar keliatan "AI mikir"

    return StreamingResponse(generate(), media_type="text/plain")


if __name__ == "__main__":
    import uvicorn
    import socket
    
    # Ensure port 8001 is available
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex(('127.0.0.1', 8001))
    sock.close()
    
    if result == 0:
        print("⚠️  Port 8001 sudah digunakan. Hentikan process lain terlebih dahulu.")
        import sys
        sys.exit(1)
    
    print("🚀 Backend running at http://0.0.0.0:8001")
    uvicorn.run(app, host="0.0.0.0", port=8001, reload=True)
