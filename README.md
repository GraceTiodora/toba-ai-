# toba-ai0

Panduan demo dan petunjuk cepat tersedia di:

- [CARA_BIKIN_DEMO_TOBA_AI.md](docs/CARA_BIKIN_DEMO_TOBA_AI.md)

Quickstart (backend demo):

1. Aktifkan virtualenv dan install dependencies (FastAPI + uvicorn):

```bash
pip install fastapi uvicorn
```

2. Jalankan demo FastAPI:

```bash
python backend/demo_fastapi.py
```

3. Buka `http://localhost:8000/demo/recommend/Parapat` untuk melihat rekomendasi contoh.

Frontend heatmap example ada di `frontend/ui/toba-ai/src/components/HeatmapDemo.jsx` (snippet).