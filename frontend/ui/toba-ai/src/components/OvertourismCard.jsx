export default function OvertourismCard({ data }) {
  if (!data) return null;

  const stripBullet = (value) => String(value || "").replace(/^•\s*/, "").trim();
  const reasons = (data.formatted_reasons || data.reasons || [])
    .map(stripBullet)
    .filter(Boolean);

  const currentName = data.selected_destination || data.name || "";
  const alternativeRows = data.alternatives_table || data.alternatives || data.alternative_destinations || [];
  const alternatives = alternativeRows
    .slice(0, 3)
    .map((item) => ({
      name: item.name || item.destination || item.label,
      crowd: item.crowd || `${item.crowd_value ?? item.crowd_percent ?? "-"}%`,
      weather: item.weather || item.condition || "cuaca tidak tersedia",
      travel_time: item.travel_time || item.travel_time_text || "waktu perjalanan tidak tersedia",
    }))
    .filter((item) => item.name && item.name.toLowerCase() !== String(currentName).toLowerCase())
    .filter((item) => item.name);

  const recommendationName = data.recommendation || data.selected_destination || "alternatif terbaik";
  const alertText = data.crowd_alert || "Destinasi ini sedang padat.";
  const analysisSummary =
    data.ai_decision_card ||
    data.ai_recommendation_text ||
    `Toba AI merekomendasikan ${recommendationName} sebagai pilihan yang lebih nyaman hari ini.`;

  const headerStats = [
    data.crowd != null ? `${data.crowd}% crowd` : null,
    data.weather ? `Cuaca: ${data.weather}` : null,
    data.confidence ? `Confidence ${data.confidence}%` : null,
  ].filter(Boolean);

  const visibleReasons = (reasons.length ? reasons : [
    data.crowd != null ? `Crowd density ${data.crowd}%` : null,
    data.weather ? `Cuaca terdeteksi: ${data.weather}` : null,
    data.alternative ? `Alternatif terbaik: ${data.alternative}` : null,
    data.confidence ? `Confidence sistem ${data.confidence}%` : null,
  ]).filter(Boolean);

  const visibleAlternatives = alternatives.length
    ? alternatives
    : recommendationName
      ? [{
          name: recommendationName,
          crowd: data.crowd != null ? `${data.crowd}%` : "-",
          weather: data.weather || "-",
          travel_time: data.travel_time || data.travel_time_text || "-",
        }]
      : [];

  return (
    <div className="overtourism-card">
      <div className="overtourism-header">
        <div className="overtourism-tag">⚠️ Crowd Alert</div>
        <h3>{alertText}</h3>
        <p>{analysisSummary}</p>

        {headerStats.length > 0 && (
          <div className="overtourism-stats">
            {headerStats.map((stat) => (
              <span key={stat} className="overtourism-stat-pill">{stat}</span>
            ))}
          </div>
        )}
      </div>

      <div className="overtourism-body">
        <section className="overtourism-section">
          <div className="overtourism-section-title">Alasan rekomendasi</div>
          <ul className="overtourism-reasons">
            {visibleReasons.slice(0, 4).map((reason, idx) => (
              <li key={idx}>{reason}</li>
            ))}
          </ul>
        </section>

        <section className="overtourism-section">
          <div className="overtourism-section-title">Alternative destination</div>
          <div className="overtourism-alt-list">
            {visibleAlternatives.slice(0, 2).map((alt, idx) => (
              <div key={alt.name || idx} className="overtourism-alt-item">
                <div className="overtourism-alt-index">{idx + 1}.</div>
                <div className="overtourism-alt-main">
                  <div className="overtourism-alt-name">{alt.name}</div>
                  <div className="overtourism-alt-meta">
                    <span className="overtourism-pill">{alt.crowd}</span>
                    <span>{alt.weather}</span>
                    <span>{alt.travel_time}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>

      <style>{`
        .overtourism-card {
          width: min(840px, 100%);
          border-radius: 24px;
          background: rgba(255, 255, 255, 0.96);
          border: 1px solid rgba(148, 163, 184, 0.20);
          box-shadow: 0 18px 50px rgba(15, 23, 42, 0.08);
          overflow: hidden;
        }

        .overtourism-header {
          padding: 20px 20px 18px;
          background: linear-gradient(135deg, rgba(16, 185, 129, 0.12), rgba(14, 165, 233, 0.10));
          border-bottom: 1px solid rgba(148, 163, 184, 0.16);
        }

        .overtourism-tag {
          display: inline-flex;
          align-items: center;
          gap: 8px;
          padding: 6px 12px;
          border-radius: 999px;
          background: rgba(15, 118, 110, 0.10);
          color: #0f766e;
          font-size: 12px;
          font-weight: 800;
          margin-bottom: 12px;
        }

        .overtourism-header h3 {
          margin: 0;
          font-size: 24px;
          line-height: 1.3;
          color: #0f172a;
          font-weight: 800;
        }

        .overtourism-header p {
          margin: 10px 0 0;
          color: #0f172a;
          font-size: 15px;
          line-height: 1.6;
        }

        .overtourism-stats {
          display: flex;
          flex-wrap: wrap;
          gap: 8px;
          margin-top: 14px;
        }

        .overtourism-stat-pill {
          display: inline-flex;
          align-items: center;
          padding: 6px 10px;
          border-radius: 999px;
          background: rgba(15, 118, 110, 0.08);
          color: #0f172a;
          font-size: 12px;
          font-weight: 700;
          border: 1px solid rgba(15, 118, 110, 0.10);
        }

        .overtourism-body {
          padding: 16px 16px 18px;
          display: grid;
          gap: 14px;
        }

        .overtourism-section {
          background: #fff;
          border: 1px solid rgba(226, 232, 240, 0.95);
          border-radius: 18px;
          padding: 16px;
        }

        .overtourism-section-title {
          margin-bottom: 12px;
          color: #334155;
          font-size: 13px;
          font-weight: 800;
          text-transform: uppercase;
          letter-spacing: 0.04em;
        }

        .overtourism-reasons {
          margin: 0;
          padding-left: 20px;
          display: grid;
          gap: 10px;
          color: #0f172a;
          line-height: 1.6;
        }

        .overtourism-reasons li::marker {
          color: #0f766e;
        }

        .overtourism-alt-list {
          display: grid;
          gap: 10px;
        }

        .overtourism-alt-item {
          display: grid;
          grid-template-columns: 28px 1fr;
          gap: 10px;
          align-items: start;
          padding: 12px 14px;
          border-radius: 14px;
          background: linear-gradient(180deg, rgba(248,250,252,0.96), rgba(255,255,255,0.96));
          border: 1px solid rgba(226, 232, 240, 0.95);
        }

        .overtourism-alt-index {
          color: #0f766e;
          font-weight: 800;
          padding-top: 1px;
        }

        .overtourism-alt-name {
          font-weight: 800;
          color: #0f172a;
          margin-bottom: 6px;
        }

        .overtourism-alt-meta {
          display: flex;
          flex-wrap: wrap;
          gap: 8px;
          color: #475569;
          font-size: 13px;
        }

        .overtourism-pill {
          display: inline-flex;
          align-items: center;
          padding: 4px 9px;
          border-radius: 999px;
          background: rgba(34, 197, 94, 0.12);
          color: #15803d;
          font-weight: 700;
        }

        @media (max-width: 768px) {
          .overtourism-header h3 {
            font-size: 20px;
          }
        }
      `}</style>
    </div>
  );
}
