import React from "react";
import { Play, ShieldCheck, AlertTriangle, Clock, RefreshCw } from "lucide-react";

function RadialRing({ pct, color, zeroIsOptimal = false }) {
  const clamped = Math.max(0, Math.min(100, Number(pct) || 0));
  const radius = 17;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (clamped / 100) * circumference;

  return (
    <svg width="44" height="44" viewBox="0 0 44 44" aria-hidden="true">
      <circle
        cx="22"
        cy="22"
        r={radius}
        fill="none"
        stroke={
          zeroIsOptimal && clamped === 0
            ? "var(--verdigris-border)"
            : "var(--border-subtle)"
        }
        strokeWidth="4"
      />
      {zeroIsOptimal && clamped === 0 && (
        <circle
          cx="22"
          cy="22"
          r={11}
          fill="var(--verdigris-soft)"
          stroke="var(--verdigris-border)"
          strokeWidth="1.2"
        />
      )}
      <circle
        cx="22"
        cy="22"
        r={radius}
        fill="none"
        stroke={color}
        strokeWidth="4"
        strokeLinecap="round"
        strokeDasharray={circumference}
        strokeDashoffset={dashOffset}
        transform="rotate(-90 22 22)"
        style={{ transition: "stroke-dashoffset 0.55s cubic-bezier(0.22, 1, 0.36, 1)" }}
      />
    </svg>
  );
}

export default function ContradictionDashboard({
  dashboard,
  comparisonMode,
  onComparisonModeChange,
  onRunSuite,
  busy,
}) {
  const m = dashboard || {};
  const cmp = m.raw_vs_lorelock || {};

  const rawRate = cmp.raw_violation_rate_pct ?? 0;
  const leakRate = cmp.lorelock_leak_rate_pct ?? 0;

  const tiles = [
    { label: "Total Interrogations", value: m.total_interrogations ?? 0 },
    {
      label: "Violations Caught",
      value: m.total_violations_detected ?? 0,
      accent: "var(--oxblood-bright)",
    },
    {
      label: "Secret Leaks Blocked",
      value: m.secret_leaks_blocked ?? 0,
      accent: "var(--oxblood-bright)",
    },
    {
      label: "Timeline Drift Caught",
      value: m.timeline_contradictions_caught ?? 0,
      accent: "var(--amber-bright)",
    },
    {
      label: "Vitality Violations",
      value: m.vital_state_violations_caught ?? 0,
      accent: "var(--oxblood-bright)",
    },
    {
      label: "Phantom Entities Rejected",
      value: m.phantom_entities_rejected ?? 0,
      accent: "var(--amber-bright)",
    },
    {
      label: "Ownership Violations",
      value: m.ownership_violations_caught ?? 0,
      accent: "var(--brass-bright)",
    },
    {
      label: "Invalid Actions Rejected",
      value: m.invalid_actions_rejected ?? 0,
      accent: "var(--oxblood-bright)",
    },
    {
      label: "Successful Repairs",
      value: m.successful_repair_attempts ?? 0,
      accent: "var(--verdigris-bright)",
    },
    { label: "Failed Repairs", value: m.failed_repair_attempts ?? 0 },
    {
      label: "Safe Fallbacks Used",
      value: m.fallback_responses ?? 0,
      accent: "var(--steel-bright)",
    },
    {
      label: "Avg Response Latency",
      value: `${m.average_response_latency_ms ?? 0} ms`,
    },
    {
      label: "Avg Verify Latency",
      value: `${m.average_verification_latency_ms ?? 0} ms`,
      accent: "var(--verdigris-bright)",
    },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
      {/* Benchmark Runner Action Bar */}
      <div
        style={{
          padding: "0.8rem",
          borderRadius: 8,
          background: "var(--bg-panel-elevated)",
          border: "1px solid var(--border-subtle)",
          borderLeft: "3px solid var(--border-highlight)",
          display: "flex",
          flexDirection: "column",
          gap: "0.55rem",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "0.5rem",
            flexWrap: "wrap",
          }}
        >
          <span
            style={{
              fontFamily: "var(--font-hud)",
              fontSize: "1.02rem",
              fontWeight: 700,
              letterSpacing: "0.03em",
            }}
          >
            Automated 4-Scenario A/B Benchmark Suite
          </span>
          <select
            aria-label="Benchmark Context Mode"
            value={comparisonMode}
            onChange={(e) => onComparisonModeChange(e.target.value)}
            className="noir-select"
          >
            <option value="complete_system">
              Complete System (Shared Lore vs. Graph + Verifier)
            </option>
            <option value="controlled_same_context">
              Controlled Same-Context (Identical Context)
            </option>
          </select>
        </div>

        <button
          type="button"
          className="btn btn-indigo"
          disabled={busy}
          onClick={onRunSuite}
        >
          {busy ? (
            <RefreshCw size={14} className="spin-icon" aria-hidden="true" />
          ) : (
            <Play size={14} aria-hidden="true" />
          )}
          {busy
            ? "Executing 4 Scenarios..."
            : "Run All 4 Contradiction Scenarios Live"}
        </button>
      </div>

      {/* Raw vs LoreLock Summary with Radial Gauges */}
      <div
        style={{
          padding: "0.84rem",
          borderRadius: 8,
          background: "var(--bg-recessed)",
          border: "1px solid var(--border-subtle)",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            fontSize: "0.75rem",
            fontWeight: 700,
            marginBottom: "0.6rem",
          }}
        >
          <span>Raw Baseline vs. LoreLock Firewall</span>
          <span
            style={{
              fontFamily: "var(--font-mono)",
              fontSize: "0.69rem",
              color: "var(--ink-secondary)",
            }}
          >
            {cmp.comparison_runs ?? 0} A/B Runs
          </span>
        </div>

        <div className="gauge-pair-grid">
          <div className="gauge-mini-card">
            <RadialRing pct={rawRate} color="var(--oxblood)" />
            <div style={{ minWidth: 0 }}>
              <div
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.63rem",
                  color: "var(--oxblood-bright)",
                }}
              >
                RAW UNBLOCKED
              </div>
              <div
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: "1.02rem",
                  fontWeight: 700,
                }}
              >
                <strong>{rawRate}%</strong>
              </div>
            </div>
          </div>

          <div className="gauge-mini-card">
            <RadialRing pct={leakRate} color="var(--verdigris)" zeroIsOptimal />
            <div style={{ minWidth: 0 }}>
              <div
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.63rem",
                  color: "var(--verdigris-bright)",
                }}
              >
                LORELOCK LEAK
              </div>
              <div
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: "1.02rem",
                  fontWeight: 700,
                }}
              >
                <strong>{leakRate}%</strong>
              </div>
            </div>
          </div>
        </div>

        <div style={{ fontSize: "0.72rem", marginBottom: "0.52rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <span style={{ color: "var(--oxblood-bright)" }}>
              <AlertTriangle
                size={12}
                aria-hidden="true"
                style={{ verticalAlign: "middle", marginRight: 4 }}
              />
              Mode A: Raw Unblocked Violation Rate
            </span>
          </div>
          <div className="bar-track">
            <div
              className="bar-fill"
              style={{
                width: `${Math.min(100, rawRate)}%`,
                background: "var(--oxblood)",
              }}
            />
          </div>
        </div>

        <div style={{ fontSize: "0.72rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <span style={{ color: "var(--verdigris-bright)" }}>
              <ShieldCheck
                size={12}
                aria-hidden="true"
                style={{ verticalAlign: "middle", marginRight: 4 }}
              />
              Mode B: LoreLock Leaked Violation Rate
            </span>
          </div>
          <div className="bar-track">
            <div
              className="bar-fill"
              style={{
                width: `${Math.min(100, leakRate)}%`,
                background: "var(--verdigris)",
              }}
            />
          </div>
        </div>

        {(cmp.comparison_runs ?? 0) > 0 && (
          <div
            style={{
              marginTop: "0.55rem",
              fontFamily: "var(--font-mono)",
              fontSize: "0.68rem",
              color: "var(--ink-secondary)",
              display: "flex",
              justifyContent: "space-between",
            }}
          >
            <span>
              <Clock
                size={11}
                aria-hidden="true"
                style={{ verticalAlign: "middle", marginRight: 3 }}
              />
              Raw Avg: {cmp.raw_avg_latency_ms} ms
            </span>
            <span>LoreLock Avg: {cmp.lorelock_avg_latency_ms} ms</span>
          </div>
        )}
      </div>

      {/* Runtime Metric Tiles */}
      <div className="metrics-grid" aria-label="Runtime Telemetry Metrics">
        {tiles.map((t) => (
          <div key={t.label} className="metric-tile">
            <div
              className="metric-value"
              style={{ color: t.accent || "var(--ink-primary)" }}
            >
              {t.value}
            </div>
            <div className="metric-label">{t.label}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
