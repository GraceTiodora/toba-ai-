import React, { useEffect, useState } from "react";
import { MapContainer, TileLayer, Circle, Popup } from "react-leaflet";
import "leaflet/dist/leaflet.css";
// heat layer requires leaflet.heat plugin; see docs
// npm install leaflet leaflet.heat react-leaflet

export default function HeatmapDemo() {
  const [points, setPoints] = useState([]);
  const [dests, setDests] = useState([]);
  const [name, setName] = useState("Parapat");
  const [recommendation, setRecommendation] = useState(null);

  useEffect(() => {
    fetch("/demo/destinations")
      .then((r) => r.json())
      .then((data) => {
        // convert to [lat, lon, intensity]
        const pts = data.map((d) => [d.lat, d.lon, d.crowd / 100]);
        setPoints(pts);
        setDests(data);
      });
  }, []);

  function getRecommendation() {
    if (!name) return;
    fetch(`/demo/recommend/${encodeURIComponent(name)}`)
      .then((r) => r.json())
      .then((data) => setRecommendation(data))
      .catch((err) => setRecommendation({ error: String(err) }));
  }

  return (
    <div>
      <div style={{ height: "400px" }}>
        <MapContainer center={[-2.2, 98.2]} zoom={10} style={{ height: "100%" }}>
          <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          {/* Render circles colored by crowd level */}
          {dests && dests.length > 0 && dests.map((d) => {
            const crowd = d.crowd || 0;
            const color = crowd >= 80 ? '#ff4d4f' : crowd >= 50 ? '#faad14' : '#52c41a';
            const radius = Math.max(400, crowd * 50); // meters
            return (
              <Circle key={d.name} center={[d.lat, d.lon]} pathOptions={{ color, fillColor: color, fillOpacity: 0.4 }} radius={radius}>
                <Popup>
                  <div style={{ minWidth: 200 }}>
                    <strong>{d.name}</strong>
                    <div>📊 Crowd: {d.crowd}% {d.crowd >= 80 ? '🔴' : d.crowd >=50 ? '🟡' : '🟢'}</div>
                    <div>☁️ Weather: {d.weather}</div>
                    <div>⏱ Travel time: {d.travel_time || 'N/A'}</div>
                  </div>
                </Popup>
              </Circle>
            )
          })}
        </MapContainer>
      </div>

      <div style={{ marginTop: 12 }}>
        <label>
          Destination:&nbsp;
          <input value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <button onClick={getRecommendation} style={{ marginLeft: 8 }}>
          Get Recommendation
        </button>
      </div>

      <div style={{ marginTop: 12 }}>
        <strong>Demo points (lat,lon,intensity):</strong>
        <pre>{JSON.stringify(points, null, 2)}</pre>
      </div>

      <div style={{ marginTop: 12 }}>
        <strong>AI Recommendation:</strong>
        <div>
          {recommendation ? (
            recommendation.error ? (
              <em style={{ color: "red" }}>{recommendation.error}</em>
            ) : (
              <div style={{ border: "1px solid #ddd", padding: 12, maxWidth: 800 }}>
                {recommendation.crowd_alert && (
                  <div style={{ background: "#fff3cd", padding: 8, marginBottom: 8 }}>
                    <strong>⚠️ Crowd Alert</strong>
                    <div>{recommendation.crowd_alert}</div>
                  </div>
                )}

                <div style={{ marginBottom: 8 }}>
                  <strong>✅ Recommendation</strong>
                  <div>{recommendation.recommendation}</div>
                </div>

                <div style={{ marginBottom: 8 }}>
                  <strong>📍 Alasan Rekomendasi</strong>
                  <ul>
                    {recommendation.reasons && recommendation.reasons.length > 0 ? (
                      recommendation.reasons.map((r, i) => <li key={i}>{r}</li>)
                    ) : (
                      <li>No issues detected</li>
                    )}
                  </ul>
                </div>

                <div style={{ marginBottom: 8 }}>
                  <strong>🗺️ Alternatif Destinasi</strong>
                  <table style={{ width: "100%", borderCollapse: "collapse" }}>
                    <thead>
                      <tr>
                        <th style={{ textAlign: "left", borderBottom: "1px solid #eee" }}>Destinasi</th>
                        <th style={{ textAlign: "left", borderBottom: "1px solid #eee" }}>Crowd</th>
                        <th style={{ textAlign: "left", borderBottom: "1px solid #eee" }}>Weather</th>
                        <th style={{ textAlign: "left", borderBottom: "1px solid #eee" }}>Travel Time</th>
                      </tr>
                    </thead>
                    <tbody>
                      {recommendation.alternatives && recommendation.alternatives.map((a) => (
                        <tr key={a.name}>
                          <td style={{ padding: "6px 0" }}>{a.name}</td>
                          <td style={{ padding: "6px 0" }}>{a.crowd}% {a.crowd >= 80 ? '🔴' : a.crowd >=50 ? '🟡' : '🟢'}</td>
                          <td style={{ padding: "6px 0" }}>{a.weather}</td>
                          <td style={{ padding: "6px 0" }}>{a.travel_time}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div>
                  <strong>AI Decision:</strong>
                  <div>{recommendation.ai_decision_card}</div>
                </div>

              </div>
            )
          ) : (
            <em>No recommendation requested yet.</em>
          )}
        </div>
      </div>
    </div>
  );
}
