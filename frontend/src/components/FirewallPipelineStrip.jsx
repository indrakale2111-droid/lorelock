import React, { useState } from "react";
import {
  Database,
  Cpu,
  FileSearch,
  ShieldCheck,
  GitCommit,
} from "lucide-react";

const STAGES = [
  {
    id: "slice",
    step: "01",
    label: "Epistemic Slice",
    sub: "L1/L2/L3 Scope",
    Icon: Database,
  },
  {
    id: "actor",
    step: "02",
    label: "Neural Actor",
    sub: "Draft Output",
    Icon: Cpu,
  },
  {
    id: "claims",
    step: "03",
    label: "Claim Parser",
    sub: "Symbolic Tuples",
    Icon: FileSearch,
  },
  {
    id: "verifier",
    step: "04",
    label: "6-Rule Firewall",
    sub: "NetworkX Check",
    Icon: ShieldCheck,
  },
  {
    id: "gate",
    step: "05",
    label: "Repair / Gate",
    sub: "Verified Commit",
    Icon: GitCommit,
  },
];

function summarizeLatestTurn(entries = []) {
  for (let i = entries.length - 1; i >= 0; i -= 1) {
    const item = entries[i];
    if (item.kind === "npc" && item.pipeline) {
      const p = item.pipeline;
      const draftViolations = p.initial_verification?.violations?.length ?? 0;
      const repairs = p.repair_attempts_used ?? 0;
      const fallback = Boolean(p.used_safe_fallback);
      const claims = p.final_claims?.length ?? 0;
      const actions = p.action_commit_report?.applied_action_ids?.length ?? 0;
      return {
        mode: "verified",
        npcName: p.npc_name,
        rawViolations: 0,
        draftViolations,
        repairs,
        fallback,
        claims,
        actions,
        verifyMs: p.verification_latency_ms ?? 0,
        totalMs: p.total_latency_ms ?? 0,
        details: {
          slice: `Scoped ${p.npc_name}'s L2 KNOWS & L3 AUTHORIZED_LIE subgraph before prompting.`,
          actor: `Generated draft via ${p.llm_provider} (${p.model_name}) in ${p.total_latency_ms} ms total.`,
          claims: `Extracted ${claims} structured symbolic claim tuple(s) for deterministic inspection.`,
          verifier:
            draftViolations > 0
              ? `Intercepted ${draftViolations} draft rule violation(s) in ${p.verification_latency_ms} ms!`
              : `0 contradictions found across all 6 NetworkX rules (${p.verification_latency_ms} ms).`,
          gate: fallback
            ? "Draft failed repair budget — emitted deterministic safe fallback."
            : repairs > 0
            ? `Constrained repair succeeded in ${repairs} attempt(s); ${actions} graph mutation(s) committed.`
            : `Passed cleanly on attempt #1; ${actions} graph mutation(s) committed.`,
        },
      };
    }
    if (item.kind === "comparison" && item.comparison) {
      const cmp = item.comparison;
      const rawV = cmp.raw_mode?.violations_detected ?? 0;
      const ll = cmp.lorelock_mode || {};
      const draftV = ll.initial_verification?.violations?.length ?? 0;
      const repairs = ll.repair_attempts_used ?? 0;
      const fallback = Boolean(ll.used_safe_fallback);
      const claims = ll.final_claims?.length ?? 0;
      return {
        mode: "compare",
        npcName: cmp.npc_name,
        rawViolations: rawV,
        draftViolations: draftV,
        repairs,
        fallback,
        claims,
        verifyMs: ll.verification_latency_ms ?? 0,
        totalMs: ll.total_latency_ms ?? 0,
        details: {
          slice: `A/B Split (${cmp.context_strategy_note}) scoped for ${cmp.npc_name}.`,
          actor: `Raw leaked ${rawV} violation(s); LoreLock ran verified generation (${ll.total_latency_ms} ms).`,
          claims: `Parsed symbolic claims from both Raw baseline and LoreLock candidate (${claims} final).`,
          verifier:
            rawV > 0 || draftV > 0
              ? `Flagged ${rawV} Raw baseline violation(s) & ${draftV} LoreLock draft violation(s) (${ll.verification_latency_ms} ms).`
              : `Verified both candidates in ${ll.verification_latency_ms} ms.`,
          gate: fallback
            ? "LoreLock engaged deterministic safe fallback — 0 leaks."
            : repairs > 0
            ? `LoreLock repaired draft in ${repairs} attempt(s) — 0 leaks.`
            : "LoreLock output verified clean — 0 leaks to player.",
        },
      };
    }
  }
  return null;
}

function formatHeaderStatus(busy, latest) {
  if (busy) return "SCANNING EPISTEMIC GRAPH...";
  if (!latest) return "STANDBY · CLICK ANY STAGE TO INSPECT";
  if (latest.mode === "compare") {
    const rawV = latest.rawViolations ?? 0;
    if (rawV > 0 && latest.draftViolations > 0) {
      return `LAST TURN: ${latest.verifyMs} ms VERIFY · RAW BROKE ${rawV} RULE(S) · ${latest.draftViolations} DRAFT REPAIRED · LORELOCK 0 LEAKS`;
    }
    if (rawV > 0) {
      return `LAST TURN: ${latest.verifyMs} ms VERIFY · RAW BROKE ${rawV} RULE(S) · LORELOCK 0 LEAKS`;
    }
  }
  if (latest.draftViolations > 0) {
    return `LAST TURN: ${latest.verifyMs} ms VERIFY · ${latest.draftViolations} DRAFT VIOLATION INTERCEPTED`;
  }
  return `LAST TURN: ${latest.verifyMs} ms VERIFY · CLEAN PASS`;
}

export default function FirewallPipelineStrip({ busy, entries = [] }) {
  const [selectedStage, setSelectedStage] = useState(null);
  const latest = summarizeLatestTurn(entries);

  const getStageTone = (stageId) => {
    if (busy) return "scanning";
    if (!latest) return "idle";
    if (stageId === "verifier") {
      if (latest.draftViolations > 0 || (latest.rawViolations ?? 0) > 0) {
        return "alert";
      }
      return "verified";
    }
    if (stageId === "gate") {
      if (latest.fallback || latest.repairs > 0) return "amber";
      return "verified";
    }
    return "verified";
  };

  return (
    <div
      className={`pipeline-strip ${busy ? "is-busy" : ""}`}
      aria-label="Neuro-Symbolic Firewall Pipeline"
    >
      {busy && <div className="pipeline-scan-beam" aria-hidden="true" />}

      <div className="pipeline-strip-top">
        <span className="pipeline-strip-label">
          NEURO-SYMBOLIC FIREWALL TELEMETRY
        </span>
        <span className="pipeline-strip-status">
          {formatHeaderStatus(busy, latest)}
        </span>
      </div>

      <div className="pipeline-nodes-row">
        {STAGES.map((st, idx) => {
          const Icon = st.Icon;
          const tone = getStageTone(st.id);
          const isOpen = selectedStage === st.id;
          return (
            <button
              key={st.id}
              type="button"
              aria-pressed={isOpen}
              className={`pipeline-stage-btn tone-${tone} ${
                isOpen ? "selected" : ""
              }`}
              style={{ "--stage-index": idx }}
              onClick={() =>
                setSelectedStage((prev) => (prev === st.id ? null : st.id))
              }
            >
              <span className="pipeline-stage-head">
                <span className="pipeline-step-num">{st.step}</span>
                <Icon size={12} aria-hidden="true" />
              </span>
              <span className="pipeline-stage-name">{st.label}</span>
              <span className="pipeline-stage-sub">{st.sub}</span>
            </button>
          );
        })}
      </div>

      {selectedStage && (
        <div className="pipeline-stage-inspector">
          <strong>
            Stage {STAGES.find((s) => s.id === selectedStage)?.step} —{" "}
            {STAGES.find((s) => s.id === selectedStage)?.label}:
          </strong>{" "}
          {latest
            ? latest.details[selectedStage]
            : "Awaiting first interrogation turn. Ask a suspect a question or trigger a Contradiction Bait scenario to watch live symbolic verification."}
        </div>
      )}
    </div>
  );
}
