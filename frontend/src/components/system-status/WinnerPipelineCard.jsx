import React from "react";

export default function WinnerPipelineCard({ winnerSummary, kpis }) {
    const w = winnerSummary || {};
    const winnerRunning = w.running;
    const winnerWindowOpen = w.window_open;

    const badgeStyle = winnerRunning
        ? { background: "rgba(16,185,129,0.2)", color: "#10b981", border: "1px solid rgba(16,185,129,0.5)" }
        : winnerWindowOpen
          ? { background: "rgba(245,158,11,0.2)", color: "#f59e0b", border: "1px solid rgba(245,158,11,0.5)" }
          : { background: "rgba(100,116,139,0.2)", color: "#94a3b8", border: "1px solid rgba(100,116,139,0.4)" };

    const badgeLabel = winnerRunning ? "En ejecucion" : winnerWindowOpen ? "Ventana abierta (pausado)" : "Fuera de horario";

    return (
        <section className="glass-card ss-full-width" style={{ padding: "1.25rem" }}>
            <h3 className="ss-section-title">Winner Pipeline</h3>
            <div style={{ marginBottom: "1rem" }}>
                <span style={{ padding: "6px 14px", borderRadius: 8, fontWeight: 600, fontSize: "0.9rem", ...badgeStyle }}>
                    {badgeLabel}
                </span>
                <p className="text-muted" style={{ margin: "0.5rem 0 0", fontSize: "0.8rem" }}>
                    {winnerWindowOpen
                        ? w.window_open_until != null ? `Ventana hasta las ${w.window_open_until}` : "Horario configurado"
                        : w.next_window_opens_at != null ? `Proxima ventana: ${w.next_window_opens_at}` : "—"}
                </p>
            </div>
            {kpis != null && (
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))", gap: "1rem" }}>
                    {[
                        { label: "Productos", value: kpis.products_total, delta: kpis.products_loaded_last_24h },
                        { label: "Vectorizados", value: kpis.products_vectorized, delta: kpis.products_vectorized_last_24h },
                        { label: "Clasificados", value: kpis.products_classified, delta: kpis.products_classified_last_24h },
                        { label: "Clusterizados", value: kpis.products_clusterized, delta: kpis.products_clusterized_last_24h },
                    ].map((kpi) => (
                        <div key={kpi.label} className="ss-kpi-card">
                            <div className="ss-kpi-label">{kpi.label}</div>
                            <div className="ss-kpi-value">{kpi.value ?? 0}</div>
                            <div className="ss-kpi-delta">24h: +{kpi.delta ?? 0}</div>
                        </div>
                    ))}
                </div>
            )}
        </section>
    );
}
