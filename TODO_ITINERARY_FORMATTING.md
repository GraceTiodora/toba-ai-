# TODO_ITINERARY_FORMATTING

## Goal
Perbaiki format `rich_text` itinerary agar lebih natural/chat-like, jadwal lebih detail, dan harga lebih spesifik (tetap kompatibel dengan UI `ItineraryCard` yang melakukan parsing per hari & aktivitas).

## Steps
1. Update backend `backend/agents/itinerary_rich_agent.py`
   - Ubah format tampilan itinerary harian agar lebih chat-natural.
   - Perkaya detail harga per aktivitas (kuliner: menu + estimasi; destinasi: estimasi tiket/aktivitas berdasarkan tipe).
   - Tambahkan subtotal biaya per hari.
   - Tetap pertahankan section marker seperti `📍 HARI X ...` dan baris aktivitas yang masih bisa diparse UI.

2. Update frontend parser bila diperlukan
   - `frontend/ui/toba-ai/src/components/ItineraryCard.jsx`
   - Pastikan parsing field aktivitas (time/title/crowd/weather) tetap jalan setelah perubahan format harga.
   - Jika kita menambah baris “💰 Harga: …” per aktivitas, pastikan UI tidak rusak dan (opsional) tampilkan harga.

3. Testing
   - Jalankan skrip/test yang ada untuk itinerary output.
   - Verifikasi di frontend: kartu itinerary menampilkan jadwal + harga dengan benar.

## Done checklist
- [ ] Step 1 (backend format + harga + subtotal)
- [ ] Step 2 (frontend parser kompatibel + tampilkan harga)
- [ ] Step 3 (testing)




