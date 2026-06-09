# TODO - Kapal vs Darat (2 opsi + perbandingan)

- [ ] Implement backend routeOptions (drivingOnly + multimodalKapal)
  - [ ] Update `backend/agents/route_agent.py` untuk memanggil 2 service route
  - [ ] Buat payload response: `data.routeOptions = { drivingOnly, multimodalKapal }`

- [ ] Update frontend untuk menampilkan 2 opsi
  - [ ] Update `frontend/ui/toba-ai/src/components/RouteMap.jsx` untuk selector + bandingkan jarak/durasi
  - [ ] Update `frontend/ui/toba-ai/src/components/MapView.jsx` agar render berdasarkan opsi terpilih (polyline driving)
  - [ ] Pastikan UI bisa pilih Darat vs Kapal (estimasi) dan menampilkan 2 track yang berbeda

- [ ] Perbaiki formatting `rich_text` itinerary
  - [ ] Rapikan heading & bullet agar lebih mudah dibaca
  - [ ] Pastikan output menampilkan itinerary sebagai kegiatan sehari-hari penghuni (bukan wisata/spot)

- [ ] Itinerary: Area-based clustering (base area + cluster per hari)
  - [ ] Implement clustering in `backend/agents/itinerary_rich_agent.py`
  - [ ] Update rich_text: tambah 🗺️ STRATEGI PERJALANAN + base/transfer info
  - [ ] Test itinerary 3D2N (area=Samosir) sampai tidak acak

