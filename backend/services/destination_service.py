import json
import os

# Path ke file destinasi detail
DESTINATIONS_DETAIL_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), 
    "data",
    "destinations_detail.json"
)

def load_destinations_detail():
    """Load destinasi detail dari JSON file"""
    try:
        with open(DESTINATIONS_DETAIL_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading destinations_detail.json: {e}")
        return []

def get_destination_detail(destination_name):
    """
    Dapatkan detail lengkap destinasi berdasarkan nama
    
    Args:
        destination_name: Nama destinasi
        
    Returns:
        Dict berisi informasi lengkap destinasi atau None jika tidak ditemukan
    """
    destinations = load_destinations_detail()
    
    if not destination_name:
        return None

    name_lower = destination_name.lower()

    # 1) Exact match
    for dest in destinations:
        if dest.get("name", "").lower() == name_lower:
            return dest

    # 2) Substring match (destination_name contained in detail name)
    for dest in destinations:
        if name_lower in dest.get("name", "").lower():
            return dest

    # 3) Reverse substring (detail name contained in requested name)
    for dest in destinations:
        if dest.get("name", "").lower() in name_lower:
            return dest

    # 4) Normalized match: remove punctuation and extra spaces
    def normalize(s: str) -> str:
        import re
        s2 = re.sub(r"[^a-z0-9 ]+", " ", s.lower())
        return " ".join(s2.split())

    norm = normalize(destination_name)
    for dest in destinations:
        if normalize(dest.get("name", "")) == norm:
            return dest

    # No detailed match found
    print(f"Destination detail not found for: '{destination_name}'")
    return None

def merge_destination_info(base_destination, detail_destination=None):
    """
    Merge informasi destinasi dari dua sumber
    
    Args:
        base_destination: Data destinasi dari locations.json
        detail_destination: Data detail dari destinations_detail.json
        
    Returns:
        Dict dengan informasi lengkap destinasi
    """
    if detail_destination is None and base_destination:
        detail_destination = get_destination_detail(base_destination.get("name", ""))
    
    if detail_destination:
        # Merge dengan prioritas ke detail_destination
        return {
            **base_destination,
            **detail_destination
        }
    
    return base_destination or {}

def get_all_destinations_enriched():
    """
    Dapatkan semua destinasi dengan informasi detail yang enriched
    
    Returns:
        List dari destinations dengan informasi lengkap
    """
    return load_destinations_detail()
