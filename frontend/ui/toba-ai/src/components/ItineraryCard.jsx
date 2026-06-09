import { useState } from "react";
import "../styles/ItineraryCard.css";

export default function ItineraryCard({ text }) {
  // expand first day by default for better discoverability
  const [expandedDay, setExpandedDay] = useState(0);

  // Parse itinerary text - NEW FORMAT SUPPORT
  const parseItinerary = (text) => {
    const normalizedText = text
      .replace(/\r/g, "\n")
      .replace(/\u00A0/g, " ")
      // ensure important markers start on their own lines even if backend collapses whitespace
      // IMPORTANT: only treat "📍 Hari X" as a day marker to avoid false-positives
      // from narrative/budget lines like "Hari 2: kurangi aktivitas ...".
      .replace(/(📍\s*Hari\s*\d+\s*[:\-])/gi, "\n$1\n")
      .replace(/(💰\s*ESTIMASI BIAYA\s*\(Per Orang\))/gi, "\n$1\n")
      .replace(/(📊\s*Dampak Perjalanan Kamu:)/gi, "\n$1\n")
      .replace(/(💡\s*Tips dari Saya:)/gi, "\n$1\n")
      .replace(
        /(Akomodasi\s*\d+\s*malam:|Tiket destinasi\s*&\s*aktivitas:|Transportasi\s*\(multimodal\):|Makan\s*&\s*konsumsi harian:|Oleh-oleh\s*\(opsional\):|TOTAL:|Sisa budget kamu:|Crowd Distribution Index:|UMKM Exposure Score:|Environmental Load Reduction:|Overall Score:)/gi,
        "\n$1"
      )
      .replace(/(🚗\s*Setelah itu tinggal check-out.*)/gi, "\n$1\n")
      // each activity should start on a fresh line
      .replace(/(\d{1,2}:\d{2}\s+[🚌🍽️🚢🏞️🛍️📍✨💧])/g, "\n$1")
      .replace(/\n{3,}/g, "\n\n");

    const lines = normalizedText
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);

    let header = { title: "", summary: "", base: "", budget: "" };
    let days = [];
    let budget = null;
    let metrics = null;
    let tips = [];

    // Parse header (ITINERARY marker)
    const headerLine = lines.find((line) => line.toUpperCase().includes("ITINERARY"));
    if (headerLine) {
      const titleMatch = headerLine.match(/ITINERARY\s*[^|]*/i);
      const baseMatch = headerLine.match(/BASE:\s*([^|]+)/i);
      const budgetMatch = headerLine.match(/Budget:\s*([^|]+)/i);
      header.title = titleMatch
        ? titleMatch[0].replace(/[📍📅]/g, "").trim()
        : headerLine.replace(/[📅📍]/g, "").trim();
      header.base = baseMatch ? baseMatch[1].trim() : "";
      header.budget = budgetMatch ? budgetMatch[1].trim() : "";
    }

    // extract a short intro/summary before the first day marker
    const firstDayIdx = lines.findIndex((l) => /📍\s*Hari\s*\d+/i.test(l));
    if (firstDayIdx > 0) {
      const intro = lines
        .slice(0, firstDayIdx)
        .filter((l) => l.trim())
        .join(" ");
      const introSentences = intro.split(/(?<=[.!?])\s+/).filter(Boolean);
      header.summary = introSentences.slice(0, 2).join(" ").trim();
    }

    // Split by day markers (📍 HARI X)
    const dayMarkers = [];
    lines.forEach((line, idx) => {
      if (line.match(/📍\s*Hari\s*\d+/i)) {
        dayMarkers.push(idx);
      }
    });

    // Parse each day
    for (let i = 0; i < dayMarkers.length; i++) {
      const dayStartIdx = dayMarkers[i];
      const dayEndIdx = dayMarkers[i + 1] || lines.length;

      const dayLine = lines[dayStartIdx];
      const dayMatch = dayLine.match(/Hari\s*(\d+)/i);
      const dayTitleMatch = dayLine.match(/Hari\s*\d+\s*[:\-]\s*(.+)$/i);
      const dayTitle = dayTitleMatch ? dayTitleMatch[1].trim() : "";

      let focus = "";
      let activities = [];

      for (let j = dayStartIdx + 1; j < dayEndIdx; j++) {
        const line = lines[j];

        // Get focus
        if (line.includes("Fokus:")) {
          focus = line.replace("Fokus:", "").trim();
          continue;
        }

        const timeMatch = line.match(/^(\d{1,2}:\d{2})/);
        if (timeMatch) {
          const time = timeMatch[1];
          let rest = line.slice(timeMatch[0].length).trim();

          // price like (estimasi Rp 10.000) or (estimasi Rp 10.000)
          const priceMatch = rest.match(/\(estimasi\s*Rp\s*([\d.,]+)/i);
          const price = priceMatch ? `Rp ${priceMatch[1].replace(/\./g, ".").trim()}` : null;

          // crowd: "Kepadatan sekitar 46% (sedang)"
          const crowdMatch = rest.match(/Kepadatan sekitar\s*([\d.]+)%(?:\s*\(([^)]+)\))?/i);
          const crowdPct = crowdMatch ? `${crowdMatch[1]}%` : null;
          const crowdLabel = crowdMatch && crowdMatch[2] ? crowdMatch[2] : null;

          // weather: "cuaca Light Rain 29.9°C" or "cuaca Sunny 28.4°C"
          const weatherMatch = rest.match(/cuaca\s*([A-Za-z ]+?\s*[\d.]+°C)/i);
          const weather = weatherMatch
            ? weatherMatch[1].trim() + (weatherMatch[2] ? ` ${weatherMatch[2]}` : "")
            : null;

          // distance: ±23.4 km from base or '±23.4 km dari base'
          const distMatch = rest.match(/±\s*([\d.]+)\s*km(?:\s*dari\s*base)?/i);
          const distance = distMatch ? `${distMatch[1]} km` : null;

          // title: take text up to first known marker
          const title = rest
            .split(/\(|Kepadatan|cuaca|±|Estimasi|estimasi/i)[0]
            .replace(/[\u25A0-\u2BFF]/g, "")
            .trim();

          // remaining note after extracting markers
          let note = rest;
          // remove extracted pieces for a cleaner note
          note = note.replace(/\(estimasi\s*Rp\s*[\d.,]+\)/i, "");
          note = note.replace(/Kepadatan sekitar\s*[\d.]+%\s*(?:\([^)]*\))?/i, "");
          note = note.replace(/cuaca\s*[^,\.\)]+\s*[\d.]*°C?/i, "");
          note = note.replace(/±\s*[\d.]+\s*km(?:\s*dari\s*base)?/i, "");
          note = note.replace(/^[,–\-\s.]+/, "").replace(/[\s,\.]+$/, "").trim();

          activities.push({
            time,
            title,
            price,
            crowdPct,
            crowdLabel,
            weather,
            distance,
            note,
            raw: line,
          });
        }
      }

      if (dayMatch) {
        days.push({
          day: dayMatch[1],
          title: dayTitle,
          focus: focus,
          activities: activities,
        });
      }
    }

    // Parse budget section (case-insensitive)
    const budgetStartIdx = lines.findIndex(
      (line) =>
        line.toLowerCase().includes("estimasi biaya") ||
        line.toLowerCase().includes("kira-kira biayanya")
    );
    if (budgetStartIdx !== -1) {
      budget = { items: [], total: "" };
      for (
        let i = budgetStartIdx + 1;
        i < lines.length && !lines[i].match(/^📊|^💡|^Mau saya/);
        i++
      ) {
        const line = lines[i];
        if (line.includes("Rp")) {
          if (line.includes("TOTAL:")) {
            const match = line.match(/Rp[\s\d.]+/);
            if (match) budget.total = match[0];
          } else if (line.includes(":")) {
            const parts = line.split(":");
            budget.items.push({
              label: parts[0].trim(),
              value: parts[1]?.trim() || "",
            });
          }
        }
      }
    }

    // Parse metrics section (case-insensitive marker)
    const metricsStartIdx = lines.findIndex(
      (line) => line.toLowerCase().includes("dampak perjalanan") || line.toLowerCase().includes("dampak")
    );
    if (metricsStartIdx !== -1) {
      metrics = { items: [] };
      for (
        let i = metricsStartIdx + 1;
        i < lines.length &&
          !lines[i].toLowerCase().includes("tips") &&
          !lines[i].toLowerCase().includes("mau saya");
        i++
      ) {
        const line = lines[i];
        const colonIdx = line.indexOf(":");
        if (colonIdx > -1) {
          metrics.items.push({
            label: line.substring(0, colonIdx).trim(),
            value: line.substring(colonIdx + 1).trim(),
          });
        }
      }
    }

    // Parse tips section (case-insensitive)
    const tipsStartIdx = lines.findIndex(
      (line) => line.toLowerCase().includes("tips") || line.toLowerCase().includes("waktu fleksibel")
    );
    if (tipsStartIdx !== -1) {
      for (
        let i = tipsStartIdx + 1;
        i < lines.length && !lines[i].toLowerCase().includes("mau saya");
        i++
      ) {
        const line = lines[i].trim();
        if (
          line.startsWith("•") ||
          line.startsWith("-") ||
          line.startsWith("✅") ||
          line.startsWith("⏱️") ||
          line.startsWith("💡") ||
          line.startsWith("🌙") ||
          line.startsWith("🚗")
        ) {
          tips.push(line.replace(/^[•\-✅]\s*/, "").trim());
        }
      }
      // dedupe and limit tips to avoid long repeated lists
      tips = Array.from(new Set(tips)).slice(0, 8);
    }

    return { header, days, budget, metrics, tips };
  };

  const itinerary = parseItinerary(text);

  return (
    <div className="itinerary-card">
      <div className="itinerary-hero">
        {(() => {
          const baseName = (itinerary.header.base || itinerary.base || "Danau Toba").trim();
          const thumbSrc = `https://source.unsplash.com/600x400/?${encodeURIComponent(baseName)}`;
          return (
            <>
              <div className="itinerary-hero-text">
                <div className="hero-title">{itinerary.header.title || "Rencana Perjalanan"}</div>
                <div className="hero-sub">{itinerary.header.base ? `Base: ${itinerary.header.base}` : ""}</div>
                {/* link and route buttons removed per user request */}
              </div>
            </>
          );
        })()}
      </div>

      {/* Header */}
      <div className="itinerary-header">
        <div className="header-left">
          <h2>📅 {itinerary.header.title || "Rencana Perjalanan"}</h2>
          <div className="header-meta-row">
            {itinerary.header.base && <span className="header-chip">BASE: {itinerary.header.base}</span>}
            {itinerary.header.budget && itinerary.header.budget !== "-" && (
              <span className="header-chip header-chip-accent">Budget: {itinerary.header.budget}</span>
            )}
          </div>
          {itinerary.header.summary && <div className="header-summary">{itinerary.header.summary}</div>}
        </div>
        <div className="header-right">
          {itinerary.budget && itinerary.budget.total && (
            <div className="header-budget">{itinerary.budget.total}</div>
          )}
        </div>
      </div>

      {/* Days */}
      <div className="itinerary-days">
        {itinerary.days.map((day, idx) => (
          <div key={idx} className="itinerary-day-card">
            <div
              className="day-header"
              onClick={() => setExpandedDay(expandedDay === idx ? null : idx)}
            >
              <div className="day-title">
                <span className="day-badge">Hari {day.day}</span>
                <h3>{day.title || `Hari ${day.day}`}</h3>
              </div>
              <span className="expand-icon">{expandedDay === idx ? "▼" : "▶"}</span>
            </div>

            {day.focus && (
              <div className="day-focus">
                <strong>Fokus:</strong> {day.focus}
              </div>
            )}

            {expandedDay === idx && (
              <div className="day-activities">
                {day.activities.map((act, actIdx) => (
                  <div key={actIdx} className="activity">
                    <div className="activity-time">{act.time}</div>
                    <div className="activity-content">
                      <h4>{act.title || act.raw}</h4>
                      <div className="activity-meta">
                        {act.crowdPct && (
                          <span className="meta-pill">👥 {act.crowdPct}{act.crowdLabel ? ` (${act.crowdLabel})` : ""}</span>
                        )}
                        {act.weather && (
                          <span className="meta-pill">🌤️ {act.weather}</span>
                        )}
                        {act.distance && (
                          <span className="distance-badge">📏 {act.distance}</span>
                        )}
                        {act.price && (
                          <span className="cost-badge">💰 {act.price}</span>
                        )}
                      </div>
                      {act.note && <div className="note">{act.note}</div>}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Budget */}
      {itinerary.budget && (
        <div className="itinerary-section">
          <h3 className="section-title">💰 Estimasi Biaya (Per Orang)</h3>
          <div className="budget-list">
            {itinerary.budget.items.map((item, idx) => (
              <div key={idx} className="budget-item">
                <span className="budget-label">{item.label}</span>
                <span className="budget-value">{item.value}</span>
              </div>
            ))}
          </div>
          {itinerary.budget.total && (
            <div className="budget-total">
              <strong>TOTAL</strong>
              <strong>{itinerary.budget.total}</strong>
            </div>
          )}
        </div>
      )}

      {/* Impact Metrics - Hidden per user request */}

      {/* Tips section removed per user request */}

      {/* Action Buttons */}
      <div className="itinerary-actions">
        <button className="action-btn">💾 Simpan</button>
        <button className="action-btn">📤 Bagikan</button>
        <button className="action-btn">🔄 Ubah</button>
      </div>
    </div>
  );
}

