"use client";

import { useMemo, useState } from "react";
import { SURABAYA_SAMPLE_PINGS, SURABAYA_SAMPLE_SHIPMENTS } from "@/lib/sampleData";
import { analyzeFleetTelemetry, answerCopilotQuery } from "@/lib/telemetryEngine";
import type { AnomalySeverity } from "@/lib/types";

const PRESET_QUESTIONS = [
  "Which route has the highest idle fuel waste?",
  "List critical cold-chain alerts",
  "Summarize SCOR reliability and OTIF",
  "Which corridor needs urgent turnaround?",
];

export default function FleetTelemetryCopilotPage() {
  const briefing = useMemo(
    () => analyzeFleetTelemetry(SURABAYA_SAMPLE_SHIPMENTS, SURABAYA_SAMPLE_PINGS),
    [],
  );

  const [severityFilter, setSeverityFilter] = useState<"all" | AnomalySeverity>("all");
  const [question, setQuestion] = useState(PRESET_QUESTIONS[0]);
  const [copilotReply, setCopilotReply] = useState(() =>
    answerCopilotQuery(briefing, PRESET_QUESTIONS[0]),
  );

  const filteredAnomalies = useMemo(() => {
    if (severityFilter === "all") return briefing.anomalies;
    return briefing.anomalies.filter((a) => a.severity === severityFilter);
  }, [briefing.anomalies, severityFilter]);

  const scor = briefing.scor_summary;

  function handleAsk(promptText: string) {
    setQuestion(promptText);
    setCopilotReply(answerCopilotQuery(briefing, promptText));
  }

  return (
    <main className="dashboard-shell">
      <header className="topbar">
        <div>
          <div className="kpi-label">East Java &amp; Surabaya Corridor Operations</div>
          <h1 style={{ margin: "0.2rem 0 0", fontSize: "1.65rem" }}>
            Logistics &amp; Fleet Telemetry AI Copilot
          </h1>
        </div>
        <div className="kpi-sub">{briefing.headline}</div>
      </header>

      <section aria-label="SCOR Scorecard KPIs" className="kpi-grid">
        <article className="panel">
          <div className="kpi-label">Overall SCOR Index</div>
          <div className="kpi-value">{scor.overall_scor_index} / 100</div>
          <div className="kpi-sub">Composite Reliability, Speed, Cost &amp; Asset Score</div>
        </article>
        <article className="panel">
          <div className="kpi-label">Reliability (POF / OTIF)</div>
          <div className="kpi-value">{scor.perfect_order_fulfillment_pct}%</div>
          <div className="kpi-sub">
            OTIF {scor.on_time_in_full_pct}% · Damage-Free {scor.damage_free_delivery_pct}%
          </div>
        </article>
        <article className="panel">
          <div className="kpi-label">Responsiveness</div>
          <div className="kpi-value">{scor.order_fulfillment_cycle_hours} hrs</div>
          <div className="kpi-sub">Avg Hub Dwell: {scor.avg_dwell_hours} hrs</div>
        </article>
        <article className="panel">
          <div className="kpi-label">Cost &amp; Idle Waste</div>
          <div className="kpi-value">IDR {scor.cost_per_km_idr.toLocaleString("en-US")}/km</div>
          <div className="kpi-sub">
            Idle Fuel Loss: IDR {scor.idle_waste_cost_idr.toLocaleString("en-US")}
          </div>
        </article>
        <article className="panel">
          <div className="kpi-label">Asset Utilization</div>
          <div className="kpi-value">{scor.fleet_utilization_pct}%</div>
          <div className="kpi-sub">Reroute Agility: {scor.reroute_agility_score} / 100</div>
        </article>
      </section>

      <section className="main-columns">
        <article className="panel">
          <h2 id="route-table-heading" style={{ marginTop: 0, fontSize: "1.1rem" }}>
            Corridor Route Analytics
          </h2>
          <div
            tabIndex={0}
            role="region"
            aria-labelledby="route-table-heading"
            className="table-wrapper"
          >
            <table>
              <caption>Surabaya Port &amp; Industrial Estate Telemetry Summary</caption>
              <thead>
                <tr>
                  <th>Route</th>
                  <th>Score</th>
                  <th>On-Time</th>
                  <th>Distance</th>
                  <th>Fuel</th>
                  <th>Idle Ratio</th>
                  <th>Idle Loss (IDR)</th>
                </tr>
              </thead>
              <tbody>
                {briefing.route_metrics.map((route) => (
                  <tr key={route.route_id}>
                    <th>{route.route_id}</th>
                    <td data-label="Score">{route.route_efficiency_score}/100</td>
                    <td data-label="On-Time">{route.on_time_rate_pct}%</td>
                    <td data-label="Distance">{route.total_distance_km} km</td>
                    <td data-label="Fuel">{route.actual_km_per_liter} km/L</td>
                    <td data-label="Idle Ratio">{route.idle_ratio_pct}%</td>
                    <td data-label="Idle Loss">
                      {route.idle_fuel_cost_idr.toLocaleString("en-US")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </article>

        <article className="panel">
          <h2 style={{ marginTop: 0, fontSize: "1.1rem" }}>AI Copilot Advisor</h2>
          <p className="kpi-sub" style={{ marginTop: 0 }}>
            {briefing.narrative_summary}
          </p>
          <div className="filter-row">
            {PRESET_QUESTIONS.map((preset) => (
              <button
                key={preset}
                type="button"
                className="pill-btn"
                aria-pressed={question === preset}
                onClick={() => handleAsk(preset)}
              >
                {preset}
              </button>
            ))}
          </div>
          <form
            className="copilot-form"
            onSubmit={(e) => {
              e.preventDefault();
              handleAsk(question);
            }}
          >
            <input
              aria-label="Ask Fleet Telemetry Copilot"
              className="copilot-input"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about idle fuel, cold-chain alerts, or SCOR KPIs..."
            />
            <button className="copilot-submit" type="submit">
              Ask Copilot
            </button>
          </form>
          <div
            style={{
              marginTop: "0.9rem",
              padding: "0.85rem",
              borderRadius: "8px",
              background: "var(--bg)",
              border: "1px solid var(--border)",
              fontSize: "0.92rem",
            }}
          >
            {copilotReply}
          </div>
        </article>
      </section>

      <section className="panel">
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "0.75rem",
            marginBottom: "0.75rem",
          }}
        >
          <h2 style={{ margin: 0, fontSize: "1.1rem" }}>
            Shipment Anomaly Detection Feed ({filteredAnomalies.length})
          </h2>
          <div className="filter-row" style={{ marginBottom: 0 }}>
            {(["all", "critical", "high", "medium"] as const).map((sev) => (
              <button
                key={sev}
                type="button"
                className="pill-btn"
                aria-pressed={severityFilter === sev}
                onClick={() => setSeverityFilter(sev)}
              >
                {sev.toUpperCase()}
              </button>
            ))}
          </div>
        </div>

        <div style={{ display: "grid", gap: "0.7rem" }}>
          {filteredAnomalies.map((alert) => (
            <div
              key={alert.alert_id}
              style={{
                padding: "0.85rem 1rem",
                borderRadius: "8px",
                border: "1px solid var(--border)",
                background: "var(--surface-elevated)",
              }}
            >
              <div
                style={{
                  display: "flex",
                  flexWrap: "wrap",
                  justifyContent: "space-between",
                  gap: "0.5rem",
                }}
              >
                <strong>
                  {alert.shipment_id} · {alert.vehicle_id} ({alert.route_id})
                </strong>
                <span className={`badge badge-${alert.severity}`}>
                  {alert.severity} · {alert.anomaly_type} · {alert.score}
                </span>
              </div>
              <div style={{ marginTop: "0.35rem", fontSize: "0.92rem" }}>{alert.reason}</div>
              <div className="kpi-sub" style={{ marginTop: "0.25rem" }}>
                Recommended action: {alert.recommended_action}
              </div>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}
