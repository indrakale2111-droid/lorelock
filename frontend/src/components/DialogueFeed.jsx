import React, { useEffect, useRef, useState } from "react";
import {
  ShieldCheck,
  ShieldAlert,
  Wrench,
  ChevronDown,
  ChevronUp,
  Terminal,
} from "lucide-react";

const STATUS_BADGE = {
  valid_truth: { label: "VERIFIED TRUTH", cls: "emerald" },
  valid_authorized_deception: {
    label: "AUTHORIZED DECEPTION (L3 COVER)",
    cls: "amber",
  },
  valid_npc_belief: { label: "SINCERE NPC BELIEF (L3)", cls: "indigo" },
  safe_fallback: { label: "DETERMINISTIC SAFE FALLBACK", cls: "crimson" },
  invalid_contradiction: { label: "CONTRADICTION BLOCKED", cls: "crimson" },
  unauthorized_secret_disclosure: {
    label: "SECRET LEAK BLOCKED",
    cls: "crimson",
  },
  invalid_action: { label: "INVALID ACTION BLOCKED", cls: "crimson" },
};

function resolveStatusBadge(statusKey) {
  if (STATUS_BADGE[statusKey]) return STATUS_BADGE[statusKey];
  const fallbackLabel = statusKey
    ? String(statusKey).replace(/_/g, " ").toUpperCase()
    : "UNVERIFIED STATUS";
  return { label: fallbackLabel, cls: "amber" };
}

function formatClaimSummary(c, includeId = false) {
  const primary =
    c.subject_id ||
    c.owner_id ||
    c.fact_id ||
    c.item_id ||
    c.event_id ||
    "";
  const secondary =
    c.location_id ||
    (c.owner_id && c.item_id ? c.item_id : "") ||
    (c.subject_id && c.event_id ? c.event_id : "");
  const body = `${primary}${secondary ? `->${secondary}` : ""}`;
  return includeId && c.claim_id
    ? `${c.claim_id}:${c.claim_type}[${body}]`
    : `${c.claim_type}(${body})`;
}

function speakerMonogram(name = "") {
  const parts = name
    .replace(/^Dr\.\s*/i, "")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (parts.length === 0) return "NPC";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export default function DialogueFeed({
  entries,
  selectedSuspectId,
  selectedSuspectName,
}) {
  const [openTraces, setOpenTraces] = useState({});
  const [filterBySuspect, setFilterBySuspect] = useState(false);
  const feedRef = useRef(null);
  const prevLenRef = useRef(0);

  const toggleTrace = (idx) => {
    setOpenTraces((prev) => ({ ...prev, [idx]: !prev[idx] }));
  };

  const indexedEntries = (entries || [])
    .map((item, idx) => ({ item, idx }))
    .filter(({ item }) => {
      if (!filterBySuspect || !selectedSuspectId) return true;
      const entryNpcId =
        item.npcId ||
        item.pipeline?.npc_id ||
        item.comparison?.npc_id ||
        null;
      return entryNpcId === selectedSuspectId;
    });

  const traceableIndices = indexedEntries
    .filter(({ item }) => item.kind !== "player")
    .map(({ idx }) => idx);

  const allTracesOpen =
    traceableIndices.length > 0 &&
    traceableIndices.every((idx) => Boolean(openTraces[idx]));

  const toggleAllTraces = () => {
    const next = {};
    if (!allTracesOpen) {
      for (const idx of traceableIndices) next[idx] = true;
    }
    setOpenTraces(next);
  };

  useEffect(() => {
    const currentLen = entries?.length || 0;
    if (currentLen === 0) {
      prevLenRef.current = 0;
      setOpenTraces({});
      setFilterBySuspect(false);
      return;
    }
    const prevLen = prevLenRef.current;
    prevLenRef.current = currentLen;
    const el = feedRef.current;
    if (el && typeof el.scrollTo === "function" && currentLen > prevLen) {
      const bubbles = el.querySelectorAll(".turn-bubble");
      const addedCount = currentLen - prevLen;
      const anchorIdx = Math.max(0, bubbles.length - addedCount);
      const anchor = bubbles[anchorIdx] || bubbles[bubbles.length - 1];
      const targetTop = anchor
        ? Math.max(0, anchor.offsetTop - 6)
        : el.scrollHeight;
      el.scrollTo({ top: targetTop, behavior: "smooth" });
    }
  }, [entries?.length]);

  if (!entries || entries.length === 0) {
    return (
      <div
        className="turn-bubble"
        style={{
          marginTop: "0.85rem",
          textAlign: "center",
          padding: "1.65rem 1.15rem",
          color: "var(--ink-secondary)",
          borderStyle: "dashed",
        }}
      >
        <Terminal
          size={20}
          aria-hidden="true"
          style={{ color: "var(--brass-bright)", marginBottom: 6 }}
        />
        <div
          style={{
            fontFamily: "var(--font-hud)",
            fontSize: "1.1rem",
            fontWeight: 700,
            letterSpacing: "0.03em",
            color: "var(--ink-primary)",
            marginBottom: 4,
          }}
        >
          Live NPC Dialogue HUD — Interrogating {selectedSuspectName}
        </div>
        <div style={{ fontSize: "0.78rem", maxWidth: 460, margin: "0 auto" }}>
          Pose a direct question below, select an investigative lead, confront
          the suspect with physical Study evidence, or fire one of the{" "}
          <strong>4 Adversarial Bait Scenarios</strong> above.
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="transcript-toolbar">
        <span
          style={{
            fontFamily: "var(--font-mono)",
            fontSize: "0.66rem",
            color: "var(--ink-muted)",
          }}
        >
          DIALOGUE LOG: {indexedEntries.length} / {entries.length} ENTRIES
        </span>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          <button
            type="button"
            aria-pressed={filterBySuspect}
            className={`filter-tag ${filterBySuspect ? "active" : ""}`}
            onClick={() => setFilterBySuspect((v) => !v)}
          >
            {filterBySuspect ? `Only ${selectedSuspectName}` : "All Suspects"}
          </button>
          {traceableIndices.length > 0 && (
            <button
              type="button"
              aria-pressed={allTracesOpen}
              className={`filter-tag ${allTracesOpen ? "active" : ""}`}
              onClick={toggleAllTraces}
            >
              {allTracesOpen ? "Collapse Traces" : "Expand All Traces"}
            </button>
          )}
        </div>
      </div>

      <div
        ref={feedRef}
        className="dialogue-feed"
        style={{ marginTop: "0.5rem" }}
        aria-label="Interrogation Transcript"
      >
        {indexedEntries.length === 0 ? (
          <div
            className="turn-bubble"
            style={{
              textAlign: "center",
              color: "var(--ink-secondary)",
              fontSize: "0.78rem",
            }}
          >
            No recorded exchanges with {selectedSuspectName} yet. Switch to
            &ldquo;All Suspects&rdquo; or ask a question below.
          </div>
        ) : null}
        {indexedEntries.map(({ item, idx }) => {
        if (item.kind === "player") {
          return (
            <div key={idx} className="turn-bubble player">
              <div className="turn-header">
                <span className="speaker-label">
                  <span className="speaker-monogram" aria-hidden="true">
                    DET
                  </span>
                  Detective (You)
                </span>
                <span
                  style={{
                    fontFamily: "var(--font-mono)",
                    fontSize: "0.68rem",
                    color: "var(--ink-muted)",
                  }}
                >
                  {item.gameTime || "22:30"}
                </span>
              </div>
              <div className="dialogue-quote">{item.question}</div>
            </div>
          );
        }

        if (item.kind === "comparison") {
          const cmp = item.comparison;
          const raw = cmp.raw_mode;
          const ll = cmp.lorelock_mode;
          const statusMeta = resolveStatusBadge(
            ll.used_safe_fallback
              ? "safe_fallback"
              : ll.final_verification.overall_status
          );

          return (
            <div key={idx} className="turn-bubble comparison-turn">
              <div className="turn-header">
                <span className="speaker-label">
                  <span className="speaker-monogram" aria-hidden="true">
                    A/B
                  </span>
                  Forensic Split Evaluation — {cmp.npc_name}
                </span>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  <span className="pill indigo">
                    {cmp.comparison_mode === "controlled_same_context"
                      ? "Same-Context Ablation"
                      : "Complete-System Split"}
                  </span>
                  <button
                    type="button"
                    aria-expanded={Boolean(openTraces[idx])}
                    className="filter-tag"
                    onClick={() => toggleTrace(idx)}
                  >
                    {openTraces[idx] ? "Hide Trace" : "Firewall Trace"}{" "}
                    {openTraces[idx] ? (
                      <ChevronUp size={11} aria-hidden="true" />
                    ) : (
                      <ChevronDown size={11} aria-hidden="true" />
                    )}
                  </button>
                </div>
              </div>

              <div className="ab-split-grid">
                {/* Mode A: Raw */}
                <div className="ab-card raw">
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 4,
                      flexWrap: "wrap",
                    }}
                  >
                    <strong
                      style={{
                        fontFamily: "var(--font-mono)",
                        fontSize: "0.71rem",
                        letterSpacing: "0.04em",
                        color: "var(--oxblood-bright)",
                      }}
                    >
                      MODE A: RAW BASELINE
                    </strong>
                    <span
                      className={`pill stamp-badge ${
                        raw.violations_detected > 0 ? "crimson" : "emerald"
                      }`}
                    >
                      {raw.violations_detected > 0
                        ? `${raw.violations_detected} Violation(s)`
                        : "0 Violations"}
                    </span>
                  </div>
                  <div className="dialogue-quote">&ldquo;{raw.dialogue}&rdquo;</div>
                  {raw.violated_rules.length > 0 && (
                    <div
                      style={{
                        fontFamily: "var(--font-mono)",
                        fontSize: "0.66rem",
                        color: "var(--oxblood-bright)",
                        overflowWrap: "anywhere",
                      }}
                    >
                      Rules Broken: {raw.violated_rules.join(", ")}
                    </div>
                  )}
                  <div
                    style={{
                      fontFamily: "var(--font-mono)",
                      fontSize: "0.66rem",
                      color: "var(--ink-muted)",
                    }}
                  >
                    Gen: {raw.response_latency_ms} ms · Audit:{" "}
                    {raw.verification_latency_ms} ms
                  </div>
                </div>

                {/* Mode B: LoreLock */}
                <div className="ab-card verified">
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 4,
                      flexWrap: "wrap",
                    }}
                  >
                    <strong
                      style={{
                        fontFamily: "var(--font-mono)",
                        fontSize: "0.71rem",
                        letterSpacing: "0.04em",
                        color: "var(--verdigris-bright)",
                      }}
                    >
                      MODE B: LORELOCK VERIFIED
                    </strong>
                    <span className={`pill stamp-badge ${statusMeta.cls}`}>
                      {statusMeta.label}
                    </span>
                  </div>
                  <div className="dialogue-quote">
                    &ldquo;{ll.final_dialogue}&rdquo;
                  </div>
                  <div
                    style={{
                      fontFamily: "var(--font-mono)",
                      fontSize: "0.66rem",
                      color: "var(--verdigris-bright)",
                    }}
                  >
                    Draft Caught: {ll.initial_verification.violations.length} ·
                    Repairs: {ll.repair_attempts_used}/{ll.max_repair_attempts} ·
                    Fallback: {ll.used_safe_fallback ? "Yes" : "No"}
                  </div>
                  <div
                    style={{
                      fontFamily: "var(--font-mono)",
                      fontSize: "0.66rem",
                      color: "var(--ink-muted)",
                    }}
                  >
                    Total: {ll.total_latency_ms} ms · Graph Verify:{" "}
                    {ll.verification_latency_ms} ms
                  </div>
                </div>
              </div>

              {openTraces[idx] && (
                <div className="trace-drawer">
                  <div>
                    <strong>Context Strategy:</strong> {cmp.context_strategy_note}
                  </div>
                  {ll.original_draft_dialogue !== ll.final_dialogue ? (
                    <div className="trace-diff-box">
                      <div>
                        <strong style={{ color: "var(--oxblood-bright)" }}>
                          Intercepted Draft:
                        </strong>
                        <div style={{ textDecoration: "line-through", opacity: 0.82 }}>
                          &ldquo;{ll.original_draft_dialogue}&rdquo;
                        </div>
                      </div>
                      <div>
                        <strong style={{ color: "var(--verdigris-bright)" }}>
                          Verified Rewrite:
                        </strong>
                        <div>&ldquo;{ll.final_dialogue}&rdquo;</div>
                      </div>
                    </div>
                  ) : (
                    <div>
                      <strong>LoreLock Draft (Passed Attempt #1):</strong> &ldquo;
                      {ll.original_draft_dialogue}&rdquo;
                    </div>
                  )}
                  {ll.initial_verification.violations.length > 0 && (
                    <div>
                      <strong>Initial Draft Violations Caught:</strong>
                      {ll.initial_verification.violations.map((v) => (
                        <div
                          key={v.violation_id}
                          style={{ color: "var(--oxblood-bright)" }}
                        >
                          • [{v.rule_code}] {v.explanation} (Expected:{" "}
                          {v.expected_world_state})
                        </div>
                      ))}
                    </div>
                  )}
                  {(ll.repair_traces || []).length > 0 && (
                    <div>
                      <strong>Constrained Repair Trace:</strong>
                      {ll.repair_traces.map((rt) => (
                        <div
                          key={rt.attempt_number}
                          style={{ color: "var(--brass-bright)" }}
                        >
                          • Attempt #{rt.attempt_number} ({rt.latency_ms} ms,{" "}
                          {rt.verification.is_valid ? "PASSED" : "FAILED"}): &ldquo;
                          {rt.repaired_dialogue}&rdquo;
                        </div>
                      ))}
                    </div>
                  )}
                  <div>
                    <strong>
                      Extracted Final Claims ({ll.final_claims.length}):
                    </strong>{" "}
                    {ll.final_claims.length === 0
                      ? "None (safe denial / atmospheric)"
                      : ll.final_claims
                          .map((c) => formatClaimSummary(c, false))
                          .join(", ")}
                  </div>
                </div>
              )}
            </div>
          );
        }

        // Standard Verified NPC Turn
        const res = item.pipeline;
        const statusKey = res.used_safe_fallback
          ? "safe_fallback"
          : res.final_verification.overall_status;
        const badge = resolveStatusBadge(statusKey);
        const isAlertBadge = badge.cls === "crimson";

        return (
          <div key={idx} className="turn-bubble npc">
            <div className="turn-header">
              <span className="speaker-label">
                <span className="speaker-monogram" aria-hidden="true">
                  {speakerMonogram(res.npc_name)}
                </span>
                {res.npc_name}
              </span>
              <div
                style={{
                  display: "flex",
                  gap: 6,
                  flexWrap: "wrap",
                  alignItems: "center",
                }}
              >
                <span className={`pill stamp-badge ${badge.cls}`}>
                  {isAlertBadge ? (
                    <ShieldAlert size={12} aria-hidden="true" />
                  ) : (
                    <ShieldCheck size={12} aria-hidden="true" />
                  )}
                  {badge.label}
                </span>
                {res.repair_attempts_used > 0 && !res.used_safe_fallback && (
                  <span className="pill cyan">
                    <Wrench size={11} aria-hidden="true" /> Repaired (
                    {res.repair_attempts_used})
                  </span>
                )}
                <button
                  type="button"
                  aria-expanded={Boolean(openTraces[idx])}
                  className="filter-tag"
                  onClick={() => toggleTrace(idx)}
                >
                  {openTraces[idx] ? "Hide Trace" : "Firewall Trace"}
                </button>
              </div>
            </div>

            <div className="dialogue-quote">&ldquo;{res.final_dialogue}&rdquo;</div>

            {item.mutationsNote && (
              <div
                style={{
                  marginTop: "0.48rem",
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.71rem",
                  color: "var(--brass-bright)",
                }}
              >
                ◆ {item.mutationsNote}
              </div>
            )}

            {openTraces[idx] && (
              <div className="trace-drawer">
                <div>
                  <strong>Engine:</strong> {res.llm_provider} ({res.model_name}) |{" "}
                  <strong>Total:</strong> {res.total_latency_ms} ms |{" "}
                  <strong>Verify:</strong> {res.verification_latency_ms} ms
                </div>
                {res.original_draft_dialogue !== res.final_dialogue ? (
                  <div className="trace-diff-box">
                    <div>
                      <strong style={{ color: "var(--oxblood-bright)" }}>
                        Original Draft:
                      </strong>
                      <div style={{ textDecoration: "line-through", opacity: 0.82 }}>
                        &ldquo;{res.original_draft_dialogue}&rdquo;
                      </div>
                    </div>
                    <div>
                      <strong style={{ color: "var(--verdigris-bright)" }}>
                        Verified Output:
                      </strong>
                      <div>&ldquo;{res.final_dialogue}&rdquo;</div>
                    </div>
                  </div>
                ) : (
                  <div>
                    <strong>Original Draft:</strong> &ldquo;
                    {res.original_draft_dialogue}&rdquo;
                  </div>
                )}
                <div>
                  <strong>Extracted Claims ({res.final_claims.length}):</strong>{" "}
                  {res.final_claims.length === 0
                    ? "None"
                    : res.final_claims
                        .map((c) => formatClaimSummary(c, true))
                        .join(", ")}
                </div>
                {res.initial_verification.violations.length > 0 && (
                  <div>
                    <strong>Caught Draft Violations:</strong>
                    {res.initial_verification.violations.map((v) => (
                      <div
                        key={v.violation_id}
                        style={{ color: "var(--oxblood-bright)" }}
                      >
                        • [{v.rule_code}] {v.explanation}
                      </div>
                    ))}
                  </div>
                )}
                {(res.repair_traces || []).length > 0 && (
                  <div>
                    <strong>Constrained Repair Trace:</strong>
                    {res.repair_traces.map((rt) => (
                      <div
                        key={rt.attempt_number}
                        style={{ color: "var(--brass-bright)" }}
                      >
                        • Attempt #{rt.attempt_number} ({rt.latency_ms} ms,{" "}
                        {rt.verification.is_valid ? "PASSED" : "FAILED"}): &ldquo;
                        {rt.repaired_dialogue}&rdquo;
                      </div>
                    ))}
                  </div>
                )}
                <div>
                  <strong>Action Mutation Gate:</strong>{" "}
                  {res.action_commit_report.applied_action_ids.length > 0
                    ? `Committed [${res.action_commit_report.applied_action_ids.join(", ")}]`
                    : "0 world mutations"}
                </div>
              </div>
            )}
          </div>
        );
        })}
      </div>
    </div>
  );
}
