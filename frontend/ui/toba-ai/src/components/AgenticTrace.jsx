import { useState } from "react";

/**
 * AgenticTrace Component
 * 
 * Displays the reasoning trace from the Agentic AI system, showing the
 * Observe → Analyze → Simulate → Decide → Act workflow cycle.
 * 
 * This component provides transparency into how the AI makes decisions
 * by showing the data and reasoning at each step of the workflow.
 */

export default function AgenticTrace({ trace, metrics }) {
  const [isExpanded, setIsExpanded] = useState(false);

  if (!trace) return null;

  const phases = [
    {
      key: "observe",
      label: "👁️ Observe",
      description: "Pengumpulan data kondisi real-time",
      icon: "👁️",
      color: "#2f9a93",
    },
    {
      key: "analyze",
      label: "🔍 Analyze",
      description: "Analisis dan pemrosesan data",
      icon: "🔍",
      color: "#8c5ae6",
    },
    {
      key: "simulate",
      label: "🔄 Simulate",
      description: "Simulasi skenario dan proyeksi",
      icon: "🔄",
      color: "#f29b39",
    },
    {
      key: "decide",
      label: "⚖️ Decide",
      description: "Pengambilan keputusan berbasis data",
      icon: "⚖️",
      color: "#e74c3c",
    },
    {
      key: "act",
      label: "🎯 Act",
      description: "Eksekusi dan rekomendasi tindakan",
      icon: "🎯",
      color: "#27ae60",
    },
  ];

  const renderPhaseContent = (items) => {
    if (!items || items.length === 0) return <span className="trace-empty">Tidak ada data</span>;

    return items.map((item, idx) => {
      if (typeof item === "string") {
        return (
          <div key={idx} className="trace-item">
            <span className="trace-bullet">•</span>
            <span>{item}</span>
          </div>
        );
      }

      if (typeof item === "object") {
        return (
          <div key={idx} className="trace-item trace-item-object">
            {item.selected && (
              <div className="trace-sub-item">
                <strong>Dipilih:</strong> {item.selected}
              </div>
            )}
            {item.reason && (
              <div className="trace-sub-item">
                <strong>Alasan:</strong> {item.reason}
              </div>
            )}
            {item.scenario && (
              <div className="trace-sub-item">
                <strong>Skenario:</strong> {item.scenario}
              </div>
            )}
            {item.expected && (
              <div className="trace-sub-item">
                <strong>Ekspektasi:</strong> {item.expected}
              </div>
            )}
            {item.fastestMode && (
              <div className="trace-sub-item">
                <strong>Mode tercepat:</strong> {item.fastestMode}
              </div>
            )}
            {item.driving !== undefined && (
              <div className="trace-sub-item">
                <strong>Darat:</strong> {item.driving} menit
              </div>
            )}
            {item.kapal !== undefined && (
              <div className="trace-sub-item">
                <strong>Kapal:</strong> {item.kapal} menit
              </div>
            )}
            {item.crowd_percent !== undefined && (
              <div className="trace-sub-item">
                <strong>Crowd:</strong> {item.crowd_percent}%
              </div>
            )}
            {item.ues !== undefined && (
              <div className="trace-sub-item">
                <strong>UES:</strong> {item.ues.toFixed(2)}
              </div>
            )}
            {item.elr !== undefined && (
              <div className="trace-sub-item">
                <strong>ELR:</strong> {item.elr.toFixed(2)}
              </div>
            )}
          </div>
        );
      }

      return <div key={idx}>{String(item)}</div>;
    });
  };

  return (
    <div className="agentic-trace-container">
      {isExpanded && (
        <div className="agentic-trace animate-fade-in-up">
          {/* Metrics Summary */}
          {metrics && (
            <div className="trace-metrics-summary">
              <h4>⚖️ Skor Optimasi Multi-Objektif</h4>
              <div className="metrics-grid">
                {metrics.multi_objective && (
                  <>
                    <div className="metric-item">
                      <span className="metric-label">C</span>
                      <span className="metric-value">{metrics.multi_objective.C?.toFixed(2) || "-"}</span>
                      <span className="metric-desc">Crowd Distribution</span>
                    </div>
                    <div className="metric-item">
                      <span className="metric-label">U</span>
                      <span className="metric-value">{metrics.multi_objective.U?.toFixed(2) || "-"}</span>
                      <span className="metric-desc">UMKM Exposure</span>
                    </div>
                    <div className="metric-item">
                      <span className="metric-label">E</span>
                      <span className="metric-value">{metrics.multi_objective.E?.toFixed(2) || "-"}</span>
                      <span className="metric-desc">Environmental</span>
                    </div>
                    <div className="metric-item">
                      <span className="metric-label">T</span>
                      <span className="metric-value">{metrics.multi_objective.T?.toFixed(2) || "-"}</span>
                      <span className="metric-desc">Travel Efficiency</span>
                    </div>
                    <div className="metric-item metric-composite">
                      <span className="metric-label">★</span>
                      <span className="metric-value">{metrics.multi_objective.composite?.toFixed(3) || "-"}</span>
                      <span className="metric-desc">Composite Score</span>
                    </div>
                  </>
                )}
                {metrics.CDI && (
                  <div className="metric-item">
                    <span className="metric-label">CDI</span>
                    <span className="metric-value">{metrics.CDI.toFixed(2)}</span>
                    <span className="metric-desc">Crowd Distribution Index</span>
                  </div>
                )}
                {metrics.UES && (
                  <div className="metric-item">
                    <span className="metric-label">UES</span>
                    <span className="metric-value">{metrics.UES.toFixed(2)}</span>
                    <span className="metric-desc">UMKM Exposure Score</span>
                  </div>
                )}
                {metrics.ELR && (
                  <div className="metric-item">
                    <span className="metric-label">ELR</span>
                    <span className="metric-value">{metrics.ELR.toFixed(2)}</span>
                    <span className="metric-desc">Environmental Load Reduction</span>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Workflow Phases */}
          <div className="trace-phases">
            {phases.map((phase) => {
              const items = trace[phase.key];
              if (!items || items.length === 0) return null;

              return (
                <div key={phase.key} className="trace-phase" style={{ borderLeftColor: phase.color }}>
                  <div className="trace-phase-header" style={{ backgroundColor: phase.color + "15" }}>
                    <span className="phase-icon">{phase.icon}</span>
                    <div className="phase-info">
                      <span className="phase-label">{phase.label}</span>
                      <span className="phase-description">{phase.description}</span>
                    </div>
                  </div>
                  <div className="trace-phase-content">
                    {renderPhaseContent(items)}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <style>{`
        .agentic-trace-container {
          margin-top: 12px;
        }

        .trace-toggle-button {
          display: flex;
          align-items: center;
          gap: 8px;
          padding: 8px 16px;
          background: rgba(140, 90, 230, 0.1);
          border: 1px solid rgba(140, 90, 230, 0.3);
          border-radius: 8px;
          color: #8c5ae6;
          font-size: 13px;
          cursor: pointer;
          transition: all 0.2s;
          width: 100%;
          text-align: left;
        }

        .trace-toggle-button:hover {
          background: rgba(140, 90, 230, 0.15);
        }

        .toggle-icon {
          font-size: 12px;
        }

        .agentic-trace {
          margin-top: 12px;
          background: rgba(255, 255, 255, 0.05);
          border-radius: 12px;
          padding: 16px;
          border: 1px solid rgba(255, 255, 255, 0.1);
        }

        .trace-metrics-summary {
          margin-bottom: 16px;
          padding-bottom: 16px;
          border-bottom: 1px solid rgba(255, 255, 255, 0.1);
        }

        .trace-metrics-summary h4 {
          margin: 0 0 12px 0;
          font-size: 14px;
          color: #e0e0e0;
        }

        .metrics-grid {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
          gap: 8px;
        }

        .metric-item {
          display: flex;
          flex-direction: column;
          align-items: center;
          padding: 8px;
          background: rgba(255, 255, 255, 0.05);
          border-radius: 8px;
        }

        .metric-label {
          font-size: 18px;
          font-weight: bold;
          color: #8c5ae6;
        }

        .metric-value {
          font-size: 20px;
          font-weight: bold;
          color: #fff;
          margin: 4px 0;
        }

        .metric-desc {
          font-size: 10px;
          color: #888;
          text-align: center;
        }

        .metric-composite {
          background: rgba(140, 90, 230, 0.2);
          border: 1px solid rgba(140, 90, 230, 0.4);
        }

        .metric-composite .metric-label {
          color: #f29b39;
        }

        .trace-phases {
          display: flex;
          flex-direction: column;
          gap: 12px;
        }

        .trace-phase {
          border-left: 3px solid;
          padding-left: 12px;
        }

        .trace-phase-header {
          display: flex;
          align-items: center;
          gap: 8px;
          padding: 8px 12px;
          border-radius: 8px 8px 0 0;
          margin-left: -12px;
        }

        .phase-icon {
          font-size: 16px;
        }

        .phase-info {
          display: flex;
          flex-direction: column;
        }

        .phase-label {
          font-size: 13px;
          font-weight: 600;
          color: #e0e0e0;
        }

        .phase-description {
          font-size: 11px;
          color: #888;
        }

        .trace-phase-content {
          padding: 8px 0 8px 12px;
        }

        .trace-item {
          font-size: 13px;
          color: #ccc;
          margin-bottom: 4px;
          line-height: 1.4;
        }

        .trace-bullet {
          color: #888;
          margin-right: 6px;
        }

        .trace-item-object {
          padding: 8px;
          background: rgba(255, 255, 255, 0.03);
          border-radius: 6px;
          margin-bottom: 8px;
        }

        .trace-sub-item {
          font-size: 12px;
          color: #bbb;
          margin-bottom: 2px;
        }

        .trace-sub-item strong {
          color: #e0e0e0;
        }

        .trace-empty {
          color: #666;
          font-style: italic;
          font-size: 12px;
        }

        @media (max-width: 600px) {
          .metrics-grid {
            grid-template-columns: repeat(3, 1fr);
          }
        }
      `}</style>
    </div>
  );
}