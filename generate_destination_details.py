#!/usr/bin/env python3
"""
Generate comprehensive destination detail data for all OSM locations.
This will create destinations_detail.json with dummy data for operating hours, prices, etc.
"""

import json
import os

# Type-based templates for dummy data
TYPE_TEMPLATES = {
    "cultural": {
        "opening": "08:00",
        "closing": "17:00",
        "adult_fee": 50000,
        "child_fee": 25000,
        "description_template": "Situs budaya bersejarah dengan nilai heritage tinggi. Merupakan destinasi utama untuk memahami tradisi dan kebudayaan lokal.",
        "highlights_template": [
            "Nilai sejarah dan budaya tinggi",
            "Arsitektur tradisional",
            "Edukasi budaya interaktif",
            "Koleksi artefak bersejarah"
        ]
    },
    "nature": {
        "opening": "06:00",
        "closing": "18:00",
        "adult_fee": 35000,
        "child_fee": 20000,
        "description_template": "Destinasi alam yang memukau dengan pemandangan spektakuler. Tempat ideal untuk hiking, fotografi, dan menikmati keindahan alam.",
        "highlights_template": [
            "Pemandangan alam menakjubkan",
            "Hiking trail yang menantang",
            "Spot fotografi terbaik",
            "Area piknik dan bersantai"
        ]
    },
    "viewpoint": {
        "opening": "06:00",
        "closing": "19:00",
        "adult_fee": 0,
        "child_fee": 0,
        "description_template": "Titik pandang strategis dengan panorama luas. Lokasi terbaik untuk menikmati sunrise atau sunset yang memukau.",
        "highlights_template": [
            "Panorama 360 derajat",
            "Sunrise/sunset spektakuler",
            "Spot foto yang ikonik",
            "Akses publik gratis"
        ]
    },
    "religious": {
        "opening": "07:00",
        "closing": "18:00",
        "adult_fee": 20000,
        "child_fee": 10000,
        "description_template": "Situs religius yang sakral dan bersejarah. Tempat spiritualitas dan kontemplasi dengan arsitektur religius yang mengesankan.",
        "highlights_template": [
            "Makna spiritual yang dalam",
            "Arsitektur religius megah",
            "Suasana tenang dan damai",
            "Nilai historis tinggi"
        ]
    },
    "port": {
        "opening": "05:00",
        "closing": "21:00",
        "adult_fee": 0,
        "child_fee": 0,
        "description_template": "Pelabuhan strategis untuk penyeberangan dan transportasi laut. Hub aktivitas nelayan lokal dan gateway menuju destinasi lain.",
        "highlights_template": [
            "Transportasi penyeberangan",
            "Aktivitas nelayan autentik",
            "Pemandangan laut indah",
            "Akses publik gratis"
        ]
    },
    "museum": {
        "opening": "09:00",
        "closing": "17:00",
        "adult_fee": 60000,
        "child_fee": 30000,
        "description_template": "Museum komprehensif yang menampilkan koleksi bersejarah dan budaya. Destinasi edukatif dengan fasilitas lengkap dan pemandu wisata berpengalaman.",
        "highlights_template": [
            "Koleksi artefak bersejarah",
            "Edukasi budaya mendalam",
            "Fasilitas modern",
            "Pemandu wisata berpengetahuan"
        ]
    },
    "city": {
        "opening": "00:00",
        "closing": "23:59",
        "adult_fee": 0,
        "child_fee": 0,
        "description_template": "Kota utama dengan fasilitas lengkap dan akses mudah. Hub komersial dan transportasi yang strategis untuk berbagai kebutuhan wisata.",
        "highlights_template": [
            "Fasilitas lengkap dan modern",
            "Aksesibilitas mudah",
            "Berbagai pilihan kuliner",
            "Shopping dan entertainment"
        ]
    },
    "island": {
        "opening": "06:00",
        "closing": "18:00",
        "adult_fee": 0,
        "child_fee": 0,
        "description_template": "Pulau eksotis dengan keindahan alam alami. Destinasi liburan sempurna dengan pemandangan pantai, aktivitas air, dan kehidupan lokal autentik.",
        "highlights_template": [
            "Pantai berpasir putih",
            "Aktivitas air menarik",
            "Kehidupan lokal autentik",
            "Pemandangan laut spektakuler"
        ]
    },
    "beach": {
        "opening": "06:00",
        "closing": "18:00",
        "adult_fee": 10000,
        "child_fee": 5000,
        "description_template": "Pantai indah dengan pasir putih dan air jernih. Tempat sempurna untuk bersantai, berenang, dan menikmati keindahan laut.",
        "highlights_template": [
            "Pasir putih yang lembut",
            "Air laut jernih",
            "Aktivitas pantai seru",
            "Sunset yang memukau"
        ]
    },
    "camping": {
        "opening": "07:00",
        "closing": "19:00",
        "adult_fee": 30000,
        "child_fee": 15000,
        "description_template": "Area camping dengan fasilitas outdoor yang lengkap. Destinasi ideal untuk petualangan keluarga dan pengalaman mendekati alam.",
        "highlights_template": [
            "Fasilitas camping lengkap",
            "Alam yang asri",
            "Aktivitas outdoor seru",
            "Pengalaman mendekati alam"
        ]
    }
}

def create_dummy_destination(location, index):
    """
    Create comprehensive dummy destination data for a location.
    """
    location_type = location.get("type", "nature")
    template = TYPE_TEMPLATES.get(location_type, TYPE_TEMPLATES["nature"])
    
    # Best time varies by type
    best_time_map = {
        "cultural": "09:00-12:00 dan 14:00-17:00",
        "nature": "06:00-08:00 (sunrise) dan 16:00-18:00 (sunset)",
        "viewpoint": "05:30-07:00 (sunrise) atau 17:00-19:00 (sunset)",
        "religious": "07:00-12:00",
        "port": "Setiap saat (terutama sore untuk sunset)",
        "museum": "09:00-12:00",
        "city": "Setiap saat",
        "island": "07:00-17:00 (cuaca optimal)",
        "beach": "06:00-09:00 (pagi) dan 16:00-18:00 (sore)",
        "camping": "07:00-18:00 (siang hari)"
    }
    
    # Enhanced description based on location area
    area = location.get("area", "Danau Toba")
    description = f"{template['description_template']} Terletak di {area}, destinasi ini menawarkan pengalaman wisata yang tak terlupakan."
    
    destination = {
        "name": location["name"],
        "type": location_type,
        "lat": location["lat"],
        "lng": location["lng"],
        "area": area,
        "operating_hours": {
            "open": template["opening"],
            "close": template["closing"],
            "days": "Setiap hari"
        },
        "entrance_fee": {
            "adult": template["adult_fee"],
            "child": template["child_fee"],
            "currency": "IDR"
        },
        "description": description,
        "highlights": template["highlights_template"][:3] + [f"Lokasi #{ index}"],
        "best_time": best_time_map.get(location_type, "09:00-17:00"),
        "rating": location.get("rating", 4.0),
        "accessibility": location.get("accessibility", 0.5),
        "baseline_crowd": location.get("baseline_crowd", 0.5),
        "weather_prefs": location.get("weather_prefs", ["sunny", "cloudy"])
    }
    
    return destination

def main():
    # Load OSM cache
    osm_cache_path = "backend/data/osm_cache.json"
    
    with open(osm_cache_path, 'r', encoding='utf-8') as f:
        osm_data = json.load(f)
    
    locations = osm_data.get("data", [])
    print(f"Generating destination details for {len(locations)} locations...")
    
    # Generate dummy data for all locations
    destinations_detail = []
    for i, location in enumerate(locations, 1):
        dest = create_dummy_destination(location, i)
        destinations_detail.append(dest)
    
    # Save to file
    output_path = "backend/data/destinations_detail.json"
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(destinations_detail, f, indent=2, ensure_ascii=False)
    
    print(f"✅ Generated {len(destinations_detail)} destination details")
    print(f"📁 Saved to: {output_path}")
    
    # Print summary
    print("\n📊 Summary by type:")
    type_count = {}
    for dest in destinations_detail:
        dest_type = dest["type"]
        type_count[dest_type] = type_count.get(dest_type, 0) + 1
    
    for dest_type, count in sorted(type_count.items()):
        print(f"   • {dest_type}: {count}")
    
    print(f"\n✨ All destinations now have:")
    print("   • Operating hours (jam buka-tutup)")
    print("   • Entrance fees (harga masuk)")
    print("   • Description (deskripsi lengkap)")
    print("   • Highlights (keunggulan utama)")
    print("   • Best time to visit (waktu terbaik)")

if __name__ == "__main__":
    main()
