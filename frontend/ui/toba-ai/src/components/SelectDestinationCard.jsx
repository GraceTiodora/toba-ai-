import { useState } from "react";

/**
 * SelectDestinationCard - Renders destination results only
 * Shows: destination info, hotels, UMKM, and natural-language next steps
 */
export default function SelectDestinationCard({ data }) {
  const [expandedSection, setExpandedSection] = useState(null);

  if (!data || !data.selected_destination) return null;

  const dest = data.selected_destination;
  const weather = data.weather || {};
  const crowd = data.crowd || {};
  const hotels = data.hotels?.hotels || [];
  const umkm = data.nearby_umkm?.umkm_list || [];

  // Tampilkan peta rute langsung saat user klik "Mulai Navigasi".
  // Abaikan followUpText panjang dari backend agar UI tidak "brantakan".
  const nextPrompt = "";


  const toggleSection = (section) => {
    setExpandedSection(expandedSection === section ? null : section);
  };

  return (
    <div className="select-destination-card">
      <div className="hero-header">
        <div className="hero-badge">Hasil Destinasi</div>
        <h2>✅ {dest.name} berhasil dipilih!</h2>
        <p>Ringkasan otomatis untuk membantu kamu lanjut tanpa perlu nanya ulang dari awal.</p>
      </div>

      {/* Quick Stats */}
      <div className="quick-stats">
        <div className="stat-item">
          <span className="stat-icon">🌤️</span>
          <span className="stat-value">{weather.temperature}°C</span>
          <span className="stat-label">{weather.condition}</span>
        </div>
        <div className="stat-item">
          <span className="stat-icon">👥</span>
          <span className="stat-value">{(crowd.score * 100).toFixed(0)}%</span>
          <span className="stat-label">{crowd.level}</span>
        </div>
        <div className="stat-item">
          <span className="stat-icon">🏨</span>
          <span className="stat-value">{hotels.length}</span>
          <span className="stat-label">Hotel</span>
        </div>
        <div className="stat-item stat-accent">
          <span className="stat-icon">🍽️</span>
          <span className="stat-value">{umkm.length}</span>
          <span className="stat-label">UMKM</span>
        </div>
      </div>

      {/* Next prompt callout (disabled) */}
      {!!nextPrompt && (
        <div className="next-step-callout">
          <div className="next-step-icon">💬</div>
          <div className="next-step-copy">{nextPrompt}</div>
        </div>
      )}

      {/* Destination Details: Operating Hours & Entrance Fee */}
      <div className="section-card destination-info-section">
        <div className="section-header static-header">
          <span>ℹ️ Informasi Destinasi</span>
        </div>
        <div className="section-content">
          <div className="destination-info-grid">
            {/* Operating Hours */}
            {dest.operating_hours && (
              <div className="info-block">
                <div className="info-label">🕐 Jam Operasional</div>
                <div className="info-value">
                  {dest.operating_hours.open} - {dest.operating_hours.close}
                </div>
                <div className="info-subtext">{dest.operating_hours.days}</div>
              </div>
            )}

            {/* Entrance Fee */}
            {dest.entrance_fee && (
              <div className="info-block">
                <div className="info-label">🎫 Harga Masuk</div>
                <div className="info-value">
                  Rp {dest.entrance_fee.adult?.toLocaleString('id-ID') || dest.entrance_fee.adult}
                </div>
                <div className="info-subtext">Dewasa (anak: Rp {dest.entrance_fee.child?.toLocaleString('id-ID') || dest.entrance_fee.child})</div>
              </div>
            )}

            {/* Best Time to Visit */}
            {dest.best_time && (
              <div className="info-block">
                <div className="info-label">⏰ Waktu Terbaik Berkunjung</div>
                <div className="info-value">{dest.best_time}</div>
              </div>
            )}

            {/* Type/Category */}
            {dest.type && (
              <div className="info-block">
                <div className="info-label">🏷️ Tipe</div>
                <div className="info-value" style={{ textTransform: 'capitalize' }}>
                  {dest.type}
                </div>
              </div>
            )}
          </div>

          {/* Description */}
          {dest.description && (
            <div className="destination-description">
              <p>{dest.description}</p>
            </div>
          )}

          {/* Highlights */}
          {dest.highlights && dest.highlights.length > 0 && (
            <div className="destination-highlights">
              <div className="highlights-label">✨ Keunggulan Utama:</div>
              <ul className="highlights-list">
                {dest.highlights.map((highlight, idx) => (
                  <li key={idx}>{highlight}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>


      {/* Hotels Section */}
      {hotels.length > 0 && (
        <div className="section-card hotels-section">
          <div
            className="section-header"
            onClick={() => toggleSection("hotels")}
          >
            <span>🏨 Penginapan Terdekat ({hotels.length})</span>
            <span className="toggle-icon">
              {expandedSection === "hotels" ? "▼" : "▶"}
            </span>
          </div>
          {expandedSection === "hotels" && (
            <div className="section-content">
              <div className="hotel-list">
                {hotels.slice(0, 5).map((h, idx) => (
                  <div key={idx} className="hotel-item">
                    <div className="hotel-name">{h.name}</div>
                    <div className="hotel-meta">
                      <span className="hotel-rating">⭐ {h.rating || 4.0}</span>
                      <span className="hotel-distance">📍 {h.distance_km || 0} km</span>
                      <span className="hotel-price">💰 {h.price || "N/A"}/malam</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* UMKM Section */}
      {umkm.length > 0 && (
        <div className="section-card umkm-section">
          <div className="section-header" onClick={() => toggleSection("umkm")}>
            <span>🍽️ UMKM & Kuliner ({umkm.length})</span>
            <span className="toggle-icon">
              {expandedSection === "umkm" ? "▼" : "▶"}
            </span>
          </div>
          {expandedSection === "umkm" && (
            <div className="section-content">
              <div className="umkm-list">
                {umkm.slice(0, 5).map((u, idx) => (
                  <div key={idx} className="umkm-item">
                    <div className="umkm-name">{u.name}</div>
                    <div className="umkm-meta">
                      <span className="umkm-type">{u.type}</span>
                      <span className="umkm-rating">⭐ {u.rating || 4.0}</span>
                      <span className="umkm-distance">📍 {u.distance_km || 0} km</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Follow-up suggestion outside card */}
      {data.followUpText && <p className="follow-up-text">{data.followUpText}</p>}



      <style>{`
        .select-destination-card {
          background: linear-gradient(180deg, rgba(255, 255, 255, 0.92), rgba(248, 250, 255, 0.88));
          border-radius: 20px;
          border: 1px solid rgba(139, 92, 246, 0.16);
          padding: 18px;
          margin: 12px 0 18px;
          backdrop-filter: blur(10px);
          box-shadow: 0 18px 50px rgba(31, 41, 55, 0.08);
        }

        .hero-header {
          margin-bottom: 16px;
        }

        .hero-badge {
          display: inline-flex;
          align-items: center;
          padding: 6px 10px;
          border-radius: 999px;
          background: rgba(139, 92, 246, 0.12);
          color: #5b21b6;
          font-size: 11px;
          font-weight: 700;
          letter-spacing: 0.08em;
          text-transform: uppercase;
          margin-bottom: 10px;
        }

        .hero-header h2 {
          margin: 0;
          font-size: 22px;
          line-height: 1.2;
          color: #1f2937;
        }

        .hero-header p {
          margin: 8px 0 0;
          color: #4b5563;
          font-size: 13px;
          line-height: 1.6;
        }

        .quick-stats {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(112px, 1fr));
          gap: 10px;
          margin-bottom: 14px;
        }

        .stat-item {
          display: flex;
          flex-direction: column;
          align-items: center;
          padding: 12px 10px;
          background: linear-gradient(180deg, rgba(245, 243, 255, 0.98), rgba(237, 233, 254, 0.95));
          border-radius: 14px;
          border: 1px solid rgba(167, 139, 250, 0.28);
          box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8);
        }

        .stat-accent {
          background: linear-gradient(180deg, rgba(233, 213, 255, 0.92), rgba(221, 214, 254, 0.95));
        }

        .stat-icon {
          font-size: 22px;
          line-height: 1;
        }

        .stat-value {
          font-size: 18px;
          font-weight: 800;
          color: #1f2937;
          margin-top: 4px;
        }

        .stat-label {
          font-size: 11px;
          color: #6b7280;
        }

        .next-step-callout {
          display: flex;
          gap: 12px;
          align-items: flex-start;
          margin: 10px 0 14px;
          padding: 14px 16px;
          border-radius: 16px;
          background: linear-gradient(135deg, rgba(139, 92, 246, 0.1), rgba(59, 130, 246, 0.08));
          border: 1px solid rgba(139, 92, 246, 0.16);
        }

        .next-step-icon {
          width: 34px;
          height: 34px;
          border-radius: 999px;
          display: grid;
          place-items: center;
          background: rgba(255, 255, 255, 0.72);
          flex: 0 0 auto;
        }

        .next-step-callout .next-step-copy {
          margin: 0;
          color: #1f2937;
          font-size: 14px;
          line-height: 1.7;
        }

        /* Destination Info Section */
        .destination-info-section {
          background: linear-gradient(135deg, rgba(139, 92, 246, 0.08), rgba(59, 130, 246, 0.05));
          border: 1px solid rgba(139, 92, 246, 0.12);
        }

        .destination-info-grid {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
          gap: 12px;
          margin-bottom: 14px;
        }

        .info-block {
          padding: 10px;
          background: rgba(255, 255, 255, 0.6);
          border-radius: 10px;
          border: 1px solid rgba(139, 92, 246, 0.1);
        }

        .info-label {
          font-size: 13px;
          font-weight: 600;
          color: #6366f1;
          margin-bottom: 4px;
        }

        .info-value {
          font-size: 15px;
          font-weight: 700;
          color: #1f2937;
          margin-bottom: 2px;
        }

        .info-subtext {
          font-size: 12px;
          color: #6b7280;
        }

        .destination-description {
          margin-bottom: 12px;
          padding: 10px;
          background: rgba(255, 255, 255, 0.4);
          border-radius: 8px;
          border-left: 3px solid #6366f1;
        }

        .destination-description p {
          margin: 0;
          font-size: 14px;
          line-height: 1.5;
          color: #374151;
        }

        .destination-highlights {
          background: rgba(240, 253, 250, 0.6);
          border-left: 3px solid #14b8a6;
          padding: 10px;
          border-radius: 8px;
        }

        .highlights-label {
          font-size: 13px;
          font-weight: 600;
          color: #0d9488;
          margin-bottom: 6px;
        }

        .highlights-list {
          list-style: none;
          padding: 0;
          margin: 0;
          display: flex;
          flex-wrap: wrap;
          gap: 6px;
        }

        .highlights-list li {
          font-size: 12px;
          background: rgba(20, 184, 166, 0.12);
          color: #0d9488;
          padding: 4px 8px;
          border-radius: 6px;
          border: 1px solid rgba(20, 184, 166, 0.2);
        }

        .route-preview-section,
        .section-card {
          margin-bottom: 12px;
          background: rgba(255, 255, 255, 0.72);
          border: 1px solid rgba(148, 163, 184, 0.18);
          border-radius: 16px;
          overflow: hidden;
        }

        .section-header {
          padding: 13px 14px;
          background: rgba(139, 92, 246, 0.08);
          cursor: pointer;
          display: flex;
          justify-content: space-between;
          align-items: center;
          font-weight: 600;
          color: #374151;
          transition: background 0.2s;
        }

        .static-header {
          cursor: default;
        }

        .section-header:hover {
          background: rgba(139, 92, 246, 0.12);
        }

        .toggle-icon {
          font-size: 12px;
        }

        .section-content {
          padding: 14px;
        }

        .hotel-list,
        .umkm-list {
          display: flex;
          flex-direction: column;
          gap: 8px;
        }

        .hotel-item,
        .umkm-item {
          padding: 10px 12px;
          background: rgba(255, 255, 255, 0.86);
          border-radius: 12px;
          border: 1px solid rgba(148, 163, 184, 0.12);
        }

        .hotel-name,
        .umkm-name {
          font-weight: 600;
          color: #111827;
          margin-bottom: 4px;
        }

        .hotel-meta,
        .umkm-meta {
          display: flex;
          gap: 12px;
          font-size: 12px;
          color: #6b7280;
          flex-wrap: wrap;
        }

        .follow-up-section {
          margin-top: 24px;
          padding: 16px 0;
          border-top: 1px solid rgba(139, 92, 246, 0.16);
        }

        .follow-up-text {
          color: #4b5563;
          font-size: 14px;
          line-height: 1.6;
          margin: 0 0 12px 0;
        }

        .follow-up-options-grid {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
          gap: 10px;
          margin-top: 12px;
        }

        .follow-up-option-btn {
          padding: 10px 14px;
          border: 1px solid rgba(139, 92, 246, 0.3);
          background: rgba(139, 92, 246, 0.08);
          color: #5b21b6;
          border-radius: 8px;
          font-size: 13px;
          font-weight: 500;
          cursor: pointer;
          transition: all 0.2s;
        }

        .follow-up-option-btn:hover {
          background: rgba(139, 92, 246, 0.16);
          border-color: rgba(139, 92, 246, 0.5);
        }
      `}</style>
    </div>
  );
}
