import { useState } from "react";

export default function Navbar({ onRequestLocation }) {
  const [locating, setLocating] = useState(false);

  const handleLocate = async () => {
    setLocating(true);
    try {
      await onRequestLocation?.();
    } catch (error) {
      console.error("GPS error:", error);
      alert(error?.message || "Gagal mendapatkan lokasi. Pastikan izin lokasi diaktifkan.");
    } finally {
      setLocating(false);
    }
  };

  return (
    <div className="top-right-badge" aria-label="Aktifkan lokasi">
      <button
        type="button"
        className="top-right-badge-btn"
        onClick={handleLocate}
        aria-label={locating ? "Mencari lokasi" : "Aktifkan lokasi"}
        title={locating ? "Mencari lokasi..." : "Aktifkan lokasi"}
      >
        {locating ? "📡" : "📍"}
      </button>
    </div>
  );
}
