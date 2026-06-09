# CARA BIKIN DEMO TOBA AI

Nah sekarang kita masuk ke bagian paling penting:
**gimana cara bikin demo-nya kelihatan “AI banget” padahal sebenarnya prototype.**

Karena di hackathon:

> yang dinilai bukan full production,
> tapi bagaimana kalian menjual “illusion of intelligence”.

Dan itu normal banget di startup/hackathon.

---

## STRUKTUR PALING AMAN

Kalian cukup bikin:

```text
Frontend UI
    ↓
Prompt User
    ↓
Rule Engine / Simple AI Logic
    ↓
Response AI
    ↓
Map + Recommendation + Simulation
```

JANGAN dulu mikirin:

* LLM besar
* AI kompleks
* multi-agent real beneran

Yang penting:
✅ terlihat adaptif
✅ terlihat reasoning
✅ terlihat real-time

---

## PALING MUDAH:

### PAKAI RULE-BASED AI

Contoh sederhana:

```python
if crowd_density > 80:
   recommend = "Tongging"
```

Lalu tampilkan:

> “Parapat sedang padat.
> Kami merekomendasikan Tongging untuk pengalaman wisata yang lebih nyaman.”

Juri bakal lihat:
✅ AI reasoning
✅ adaptive decision
✅ social impact

---

## FLOW TEKNIS DEMO

### 1. USER INPUT

Frontend:

```text
"Saya ingin pergi ke Parapat hari ini"
```

---

### 2. BACKEND CEK DATA

Contoh dummy data:

```json
{
  "parapat": {
     "crowd": 92,
     "weather": "rain",
     "umkm": 85
  }
}
```

---

### 3. AI LOGIC

```python
if crowd > 80:
   alternative = "Tongging"
```

---

### 4. RESPONSE AI

```json
{
 "status": "crowded",
 "recommendation": "Tongging",
 "reason":
   "Crowd density tinggi dan cuaca kurang optimal."
}
```

---

### 5. TAMPILKAN DI UI

Map:

* Parapat merah 🔴
* Tongging hijau 🟢

Lalu tampilkan:

```text
AI Recommendation:
Tongging lebih optimal hari ini
```

BOOM.
Kelihatan AI banget.

---

## PALING PENTING:

### BUAT HEATMAP

Karena ini yang bikin juri langsung ngerti.

---

## SEBELUM AI

Map:

```text
Parapat 🔴🔴🔴🔴
Balige 🟢
Tongging 🟢
```

---

## SESUDAH AI

Map:

```text
Parapat 🟠
Balige 🟡
Tongging 🟡
```

Lalu bilang:

> “Distribusi wisatawan menjadi lebih merata.”

INI YANG DIJUAL.

---

## PALING GAMPANG IMPLEMENTASI

### FRONTEND

Pakai:

* React
* NextJS

---

### MAP

Pakai:

* Leaflet
* OpenStreetMap

Karena gratis dan gampang.

---

### HEATMAP

Pakai:

```bash
react-leaflet
leaflet.heat
```

---

### BACKEND

Pakai:

* FastAPI

Karena cepat buat demo.

---

### DUMMY DATA

Buat aja file:

```text
destinations.json
```

Isi:

```json
[
 {
   "name": "Parapat",
   "crowd": 92,
   "weather": "rain"
 }
]
```

---

## PALING CEPAT BUAT “AI”

### AI Reason Generator

```python
reason = []

if crowd > 80:
   reason.append("crowd density tinggi")

if weather == "rain":
   reason.append("cuaca hujan")

final_reason = ", ".join(reason)
```

OUTPUT:

```text
Parapat tidak direkomendasikan karena crowd density tinggi dan cuaca hujan.
```

Juri bakal mikir:
🔥 AI reasoning
🔥 contextual AI
🔥 adaptive system

Padahal sebenarnya simple logic 😭

---

## DEMO YANG KALIAN HARUS TAMPILKAN

### SCREEN 1

Dashboard map

---

### SCREEN 2

User input prompt

---

### SCREEN 3

AI recommendation card

---

### SCREEN 4

Before vs after heatmap

---

## PALING MENANG:

### TAMBAHKAN “AGENT STATUS”

Contoh:

```text
Crowd Agent ✅
Weather Agent ✅
UMKM Agent ✅
Routing Agent ✅
```

Juri langsung:
👀 “oh multi-agent”

Padahal bisa cuma 4 function 😭

---

## KALAU MAU SUPER GILA

Tambahkan:

```text
AI Confidence: 87%
```

Atau:

```text
Environmental Impact Reduced
```

Visual kecil gini bikin demo naik level banget.

---

## INTINYA

Kalian tidak perlu:
❌ AI kompleks
❌ ML training besar
❌ real-time massive data

Untuk menang hackathon.

Yang penting:
✅ storytelling
✅ visualisasi
✅ adaptive recommendation
✅ impact sosial jelas
✅ AI terlihat “thinking”
