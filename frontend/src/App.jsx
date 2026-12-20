import React, { useEffect, useState } from "react";
import {
  Shield,
  Clock,
  Lock,
  Unlock,
  Search,
  Send,
  RotateCcw,
  FileText,
  Briefcase,
  UserCheck,
  Zap,
  Network,
  BarChart3,
  BookOpen,
  CheckCircle2,
  AlertCircle,
  SunMedium,
  MoonStar,
  CloudRain,
  Gamepad2,
  Type,
} from "lucide-react";
import { lorelockApi } from "./api";
import GraphVisualizer from "./components/GraphVisualizer";
import ContradictionDashboard from "./components/ContradictionDashboard";
import DialogueFeed from "./components/DialogueFeed";
import ManorBlueprint from "./components/ManorBlueprint";
import FirewallPipelineStrip from "./components/FirewallPipelineStrip";

const STORAGE_SESSION_KEY = "lorelock_active_session_id";
const STORAGE_THEME_KEY = "lorelock_ui_theme";
const STORAGE_FONT_KEY = "lorelock_ui_font";

const FONT_PRESETS = [
  { id: "geist", label: "Geist · Space", title: "Modern Neo-Grotesk (Geist + Space Grotesk + Outfit)" },
  { id: "syne", label: "Syne · Bold", title: "Avant-Garde Display (Syne + Space Grotesk + Outfit)" },
  { id: "sora", label: "Sora · Tech", title: "Sleek Geometric (Sora + Plus Jakarta Sans)" },
];

function SuspectCameoSvg({ suspectId }) {
  if (suspectId === "elena_vance") {
    return (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path
          d="M7.5 10.5c0-2.8 2-4.8 4.5-4.8s4.5 2 4.5 4.8c0 1.9-1.1 3.5-2.5 4.2"
          stroke="currentColor"
          strokeWidth="1.5"
        />
        <path
          d="M6.8 10.2c1.6-1.4 8.8-1.4 10.4 0"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
        <path
          d="M5.5 20c.8-2.9 3.4-4.5 6.5-4.5s5.7 1.6 6.5 4.5"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
      </svg>
    );
  }
  if (suspectId === "dr_victor_hale") {
    return (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <circle cx="12" cy="9.2" r="3.6" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="10.5" cy="9.2" r="1" fill="currentColor" />
        <circle cx="13.5" cy="9.2" r="1" fill="currentColor" />
        <path d="M11.5 9.2h1" stroke="currentColor" strokeWidth="1.2" />
        <path
          d="M5 20c.9-3.2 3.6-4.8 7-4.8s6.1 1.6 7 4.8"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
        <path d="M10 15.5L12 19l2-3.5" stroke="currentColor" strokeWidth="1.3" />
      </svg>
    );
  }
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="12" cy="8.8" r="3.6" stroke="currentColor" strokeWidth="1.5" />
      <path
        d="M5.2 20c.8-3.1 3.5-4.7 6.8-4.7s6 1.6 6.8 4.7"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
      <path
        d="M9.8 15.8l2.2 1.2 2.2-1.2-2.2-1.1-2.2 1.1z"
        fill="currentColor"
      />
    </svg>
  );
}

function hydrateFeedFromHistory(history = [], configuredModel = "gemini-2.5-flash") {
  if (!Array.isArray(history) || history.length === 0) return [];
  return history
    .map((entry) => {
      if (entry.role === "player") {
        return {
          kind: "player",
          npcId: entry.npc_id,
          question: entry.text || "",
          gameTime: entry.game_time || "22:30",
        };
      }
      if (entry.role === "npc_comparison") {
        const rawRules = entry.raw_violated_rules || [];
        return {
          kind: "comparison",
          comparison: {
            npc_id: entry.npc_id,
            npc_name: entry.speaker || entry.npc_id,
            comparison_mode: entry.comparison_mode || "complete_system",
            context_strategy_note:
              entry.comparison_mode === "controlled_same_context"
                ? "Controlled Same-Context Comparison"
                : "Complete-System Comparison",
            raw_mode: {
              dialogue: entry.raw_dialogue || "",
              violations_detected: rawRules.length,
              violated_rules: rawRules,
              response_latency_ms: entry.raw_latency_ms ?? 0,
              verification_latency_ms: entry.raw_verification_latency_ms ?? 0,
            },
            lorelock_mode: {
              original_draft_dialogue:
                entry.lorelock_draft_dialogue || entry.text || "",
              final_dialogue: entry.text || "",
              used_safe_fallback: Boolean(entry.used_safe_fallback),
              initial_verification: {
                violations: entry.lorelock_initial_violations || [],
              },
              final_verification: {
                overall_status: entry.verification_status || "valid_truth",
                violations: [],
              },
              final_claims: [],
              repair_traces: [],
              repair_attempts_used: entry.repair_attempts_used ?? 0,
              max_repair_attempts: 2,
              total_latency_ms: entry.lorelock_latency_ms ?? 0,
              verification_latency_ms:
                entry.lorelock_verification_latency_ms ?? 0,
            },
          },
        };
      }
      if (entry.role === "npc") {
        const effects = [];
        if ((entry.broken_cover_stories || []).length > 0) {
          effects.push(
            `Broke cover story (${entry.broken_cover_stories.join(", ")})`
          );
        }
        if ((entry.unlocked_locations || []).length > 0) {
          effects.push(`Unlocked ${entry.unlocked_locations.join(", ")}`);
        }
        if ((entry.newly_revealed_clues || []).length > 0) {
          effects.push(`Exposed ${entry.newly_revealed_clues.join(", ")}`);
        }
        return {
          kind: "npc",
          mutationsNote: effects.length > 0 ? effects.join(" · ") : undefined,
          pipeline: {
            npc_id: entry.npc_id,
            npc_name: entry.speaker || entry.npc_id,
            final_dialogue: entry.text || "",
            original_draft_dialogue:
              entry.original_draft_dialogue || entry.text || "",
            used_safe_fallback: Boolean(entry.used_safe_fallback),
            repair_attempts_used: entry.repair_attempts_used ?? 0,
            max_repair_attempts: 2,
            repair_traces: [],
            final_claims: [],
            initial_verification: {
              violations: entry.initial_violations || [],
            },
            final_verification: {
              overall_status: entry.verification_status || "valid_truth",
              violations: [],
            },
            action_commit_report: { applied_action_ids: [] },
            llm_provider: entry.llm_provider || "lorelock",
            model_name: configuredModel,
            total_latency_ms: entry.latency_ms ?? 0,
            verification_latency_ms: entry.verification_latency_ms ?? 0,
          },
        };
      }
      return null;
    })
    .filter(Boolean);
}

export default function App() {
  const [sessionData, setSessionData] = useState(null);
  const [loadingInit, setLoadingInit] = useState(true);
  const [busy, setBusy] = useState(false);
  const [scanningRoomId, setScanningRoomId] = useState(null);

  const [uiTheme, setUiTheme] = useState(() => {
    try {
      const qTheme = new URLSearchParams(window.location.search).get("theme");
      if (qTheme === "vellum" || qTheme === "noir") return qTheme;
      const savedTheme = window.localStorage.getItem(STORAGE_THEME_KEY);
      if (savedTheme === "vellum" || savedTheme === "noir") return savedTheme;
      return "noir";
    } catch {
      return "noir";
    }
  });
  const [uiFont, setUiFont] = useState(() => {
    try {
      const qFont = new URLSearchParams(window.location.search).get("font");
      if (FONT_PRESETS.some((f) => f.id === qFont)) return qFont;
      const savedFont = window.localStorage.getItem(STORAGE_FONT_KEY);
      if (FONT_PRESETS.some((f) => f.id === savedFont)) return savedFont;
      return "geist";
    } catch {
      return "geist";
    }
  });
  const [rainEnabled, setRainEnabled] = useState(true);

  const [selectedSuspectId, setSelectedSuspectId] = useState("arthur_pendelton");
  const [selectedRoomId, setSelectedRoomId] = useState("study");
  const [leftTab, setLeftTab] = useState("clues"); // 'clues' | 'inventory'
  const [rightTab, setRightTab] = useState("graph"); // 'graph' | 'dashboard'
  const [interrogationMode, setInterrogationMode] = useState("verified"); // 'verified' | 'compare'
  const [comparisonMode, setComparisonMode] = useState("complete_system");

  const [questionInput, setQuestionInput] = useState("");
  const [feedEntries, setFeedEntries] = useState([]);
  const [showDossier, setShowDossier] = useState(true);
  const [toast, setToast] = useState(null);
  const [recentChangedIds, setRecentChangedIds] = useState([]);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", uiTheme);
    try {
      window.localStorage.setItem(STORAGE_THEME_KEY, uiTheme);
    } catch {
      // Ignore storage quota errors
    }
  }, [uiTheme]);

  useEffect(() => {
    document.documentElement.setAttribute("data-font", uiFont);
    try {
      window.localStorage.setItem(STORAGE_FONT_KEY, uiFont);
    } catch {
      // Ignore storage quota errors
    }
  }, [uiFont]);

  useEffect(() => {
    let mounted = true;
    async function init() {
      setLoadingInit(true);
      try {
        const savedId = window.localStorage.getItem(STORAGE_SESSION_KEY);
        let data = null;
        if (savedId) {
          try {
            data = await lorelockApi.getSession(savedId);
          } catch {
            data = null;
          }
        }
        if (!data) {
          data = await lorelockApi.createSession();
          window.localStorage.setItem(STORAGE_SESSION_KEY, data.session_id);
        }
        if (mounted) {
          setSessionData(data);
          setFeedEntries(
            hydrateFeedFromHistory(
              data.conversation_history,
              data.configured_model
            )
          );
        }
      } catch (err) {
        if (mounted) {
          setToast({
            type: "error",
            text: `Failed to initialize mystery session: ${err.message}`,
          });
        }
      } finally {
        if (mounted) setLoadingInit(false);
      }
    }
    init();
    return () => {
      mounted = false;
    };
  }, []);

  const mergeUpdatedSlices = (prev, patch) => {
    if (!prev) return prev;
    return {
      ...prev,
      ...patch,
    };
  };

  const handleResetSession = async () => {
    if (!sessionData || busy) return;
    setBusy(true);
    setToast(null);
    try {
      const fresh = await lorelockApi.resetSession(sessionData.session_id);
      setSessionData(fresh);
      setFeedEntries([]);
      setRecentChangedIds([]);
      setSelectedRoomId("study");
      setSelectedSuspectId("arthur_pendelton");
      setToast({
        type: "info",
        text: "Investigation reset to a clean Midnight Study Murder NetworkX graph.",
      });
    } catch (err) {
      setToast({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const executeQuestion = async ({
    npcId,
    question,
    forceMode = null,
    scenarioId = null,
  }) => {
    const trimmed = question.trim();
    if (!trimmed || !sessionData || busy) return;
    const activeMode = forceMode || interrogationMode;

    setBusy(true);
    setToast(null);
    const pendingQuestionEntry = {
      kind: "player",
      npcId,
      question: trimmed,
      gameTime: sessionData.current_game_time,
    };
    setFeedEntries((prev) => [...prev, pendingQuestionEntry]);

    try {
      if (activeMode === "compare") {
        const res = await lorelockApi.compare({
          sessionId: sessionData.session_id,
          npcId,
          question: trimmed,
          comparisonMode,
          scenarioId,
          commitMutations: true,
        });
        setSessionData((prev) =>
          mergeUpdatedSlices(prev, {
            turn_count: res.turn_number,
            case_progress: res.case_progress,
            clues: res.clues?.length ? res.clues : prev.clues,
            locations: res.locations?.length ? res.locations : prev.locations,
            suspects: res.suspects?.length ? res.suspects : prev.suspects,
            inventory: res.inventory ?? prev.inventory,
            dashboard: res.dashboard,
            graph: res.graph,
          })
        );
        setFeedEntries((prev) => [
          ...prev,
          { kind: "comparison", comparison: res.comparison },
        ]);
        setRecentChangedIds([npcId]);
      } else {
        const res = await lorelockApi.interrogate({
          sessionId: sessionData.session_id,
          npcId,
          question: trimmed,
        });
        setSessionData((prev) =>
          mergeUpdatedSlices(prev, {
            turn_count: res.turn_number,
            case_progress: res.case_progress,
            clues: res.clues,
            locations: res.locations,
            suspects: res.suspects,
            inventory: res.inventory,
            dashboard: res.dashboard,
            graph: res.graph,
          })
        );
        setFeedEntries((prev) => [
          ...prev,
          { kind: "npc", pipeline: res.result },
        ]);
        setRecentChangedIds([npcId]);
      }
      setQuestionInput("");
    } catch (err) {
      setFeedEntries((prev) =>
        prev.filter((item) => item !== pendingQuestionEntry)
      );
      setToast({ type: "error", text: `Interrogation error: ${err.message}` });
    } finally {
      setBusy(false);
    }
  };

  const handleInspectRoom = async (locationId, itemId = null) => {
    if (!sessionData || busy) return;
    setSelectedRoomId(locationId);
    setScanningRoomId(locationId);
    setBusy(true);
    setToast(null);
    try {
      const res = await lorelockApi.inspectLocation({
        sessionId: sessionData.session_id,
        locationId,
        itemId,
      });
      setSessionData((prev) =>
        mergeUpdatedSlices(prev, {
          case_progress: res.case_progress,
          clues: res.clues,
          locations: res.locations,
          inventory: res.inventory,
          dashboard: res.dashboard,
          graph: res.graph,
        })
      );
      setRecentChangedIds([
        locationId,
        ...(res.newly_discovered_fact_ids || []),
      ]);
      setToast({
        type: res.access_granted ? "info" : "error",
        text: res.message,
      });
    } catch (err) {
      setToast({ type: "error", text: err.message });
    } finally {
      setBusy(false);
      setTimeout(() => {
        setScanningRoomId((curr) => (curr === locationId ? null : curr));
      }, 650);
    }
  };

  const handlePresentClue = async (clueId) => {
    if (!sessionData || busy) return;
    setBusy(true);
    setToast(null);
    try {
      const res = await lorelockApi.presentClue({
        sessionId: sessionData.session_id,
        npcId: selectedSuspectId,
        clueId,
      });
      setSessionData((prev) =>
        mergeUpdatedSlices(prev, {
          turn_count: res.turn_number ?? prev.turn_count,
          case_progress: res.case_progress,
          clues: res.clues,
          locations: res.locations,
          suspects: res.suspects,
          inventory: res.inventory,
          dashboard: res.dashboard,
          graph: res.graph,
        })
      );

      if (!res.action_commit.committed) {
        const viol = res.action_verification.violations[0];
        setToast({
          type: "error",
          text: `Action Gate Blocked [${viol?.rule_code || "INVALID_ACTION"}]: ${
            viol?.explanation || res.action_commit.rejected_reason
          }`,
        });
      } else {
        const effects = [];
        if (res.broken_cover_stories.length > 0) {
          effects.push(
            `Broke cover story (${res.broken_cover_stories.join(", ")})`
          );
        }
        if (res.unlocked_locations.length > 0) {
          effects.push(`Unlocked ${res.unlocked_locations.join(", ")}`);
        }
        if (res.newly_revealed_clues.length > 0) {
          effects.push(`Exposed ${res.newly_revealed_clues.join(", ")}`);
        }
        const mutationsNote =
          effects.length > 0
            ? effects.join(" · ")
            : `Updated ${selectedSuspectId} KNOWS(${res.resolved_fact_id})`;

        if (res.npc_reaction) {
          setFeedEntries((prev) => [
            ...prev,
            {
              kind: "player",
              npcId: selectedSuspectId,
              question: `[Presented Evidence: ${res.resolved_fact_id}]`,
              gameTime: sessionData.current_game_time,
            },
            {
              kind: "npc",
              pipeline: res.npc_reaction,
              mutationsNote,
            },
          ]);
        }
        setRecentChangedIds([
          selectedSuspectId,
          res.resolved_fact_id,
          ...res.unlocked_locations,
        ]);
        setToast({
          type: "info",
          text: `Verified Graph Mutation Committed: ${mutationsNote}`,
        });
      }
    } catch (err) {
      setToast({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleRunPresetScenario = async (scenario) => {
    setSelectedSuspectId(scenario.default_npc_id);
    setInterrogationMode("compare");
    await executeQuestion({
      npcId: scenario.default_npc_id,
      question: scenario.question,
      forceMode: "compare",
      scenarioId: scenario.scenario_id,
    });
  };

  const handleRunFullSuite = async () => {
    if (!sessionData || busy) return;
    setInterrogationMode("compare");
    setBusy(true);
    setToast(null);
    try {
      const res = await lorelockApi.runBenchmarkSuite({
        sessionId: sessionData.session_id,
        comparisonMode,
      });
      setSessionData((prev) =>
        mergeUpdatedSlices(prev, {
          dashboard: res.dashboard,
        })
      );
      const newCards = [];
      for (const cmp of res.suite.results) {
        newCards.push({
          kind: "player",
          npcId: cmp.npc_id,
          question: cmp.player_question,
          gameTime: cmp.game_time,
        });
        newCards.push({ kind: "comparison", comparison: cmp });
      }
      setFeedEntries((prev) => [...prev, ...newCards]);
      setToast({
        type: "info",
        text: `Executed ${res.suite.scenarios_executed} scenarios (${comparisonMode}): Raw broke ${res.suite.raw_violations_total} rules; LoreLock leaked ${res.suite.lorelock_final_violations_leaked}.`,
      });
    } catch (err) {
      setToast({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleCardMouseMove = (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const x = ((e.clientX - rect.left) / rect.width) * 100;
    const y = ((e.clientY - rect.top) / rect.height) * 100;
    e.currentTarget.style.setProperty("--spot-x", `${x.toFixed(1)}%`);
    e.currentTarget.style.setProperty("--spot-y", `${y.toFixed(1)}%`);
  };

  if (loadingInit && !sessionData) {
    return (
      <div
        style={{
          minHeight: "100vh",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          flexDirection: "column",
          gap: "0.85rem",
        }}
      >
        <div className="brand-emblem" style={{ width: 52, height: 52 }}>
          <Shield size={28} aria-hidden="true" />
        </div>
        <div
          style={{
            fontFamily: "var(--font-display)",
            fontSize: "1.02rem",
            letterSpacing: "0.1em",
            color: "var(--brass-bright)",
          }}
        >
          INITIALIZING LORELOCK TEMPORAL KNOWLEDGE GRAPH...
        </div>
      </div>
    );
  }

  const suspects = sessionData?.suspects || [];
  const locations = sessionData?.locations || [];
  const clues = sessionData?.clues || [];
  const inventory = sessionData?.inventory || [];
  const presets = sessionData?.preset_scenarios || [];
  const progress = sessionData?.case_progress || {};

  const activeSuspect =
    suspects.find((s) => s.id === selectedSuspectId) || suspects[0] || {};
  const activeRoom =
    locations.find((r) => r.id === selectedRoomId) || locations[0] || {};

  const studySearched = (progress.discovered_clues ?? 0) >= 4;
  const cellarOpened = Boolean(progress.wine_cellar_unlocked);
  const killerExposed = Boolean(
    progress.case_solved_ready || progress.arsenic_vial_discovered
  );
  const completedMilestones =
    Number(studySearched) + Number(cellarOpened) + Number(killerExposed);

  return (
    <div className="app-shell">
      {rainEnabled && <div className="rain-backdrop" aria-hidden="true" />}

      {/* Top Gaming HUD Masthead */}
      <header className="topbar">
        <div className="brand-group">
          <div className="brand-emblem">
            <Shield size={21} aria-hidden="true" />
          </div>
          <div>
            <div className="brand-title">
              LORELOCK
              <span className="pill indigo">
                <Gamepad2 size={12} aria-hidden="true" /> GAMING TRACK
              </span>
              <span className="pill amber">THE MIDNIGHT STUDY MURDER</span>
            </div>
            <div className="brand-subtitle">
              Deterministic World-State Knowledge Graph &amp; Contradiction
              Firewall for Generative AI NPCs
            </div>
          </div>
        </div>

        <div className="topbar-meta">
          <span className="pill amber" title="Authoritative Manor Clock">
            <Clock size={12} aria-hidden="true" />{" "}
            {sessionData?.current_game_time || "22:30"}
          </span>

          <span className="pill cyan" title="Investigation Clues Discovered">
            <FileText size={12} aria-hidden="true" /> Clues:{" "}
            {progress.discovered_clues ?? 3}/{progress.total_clues ?? 7}
          </span>

          <span
            className={`pill ${
              sessionData?.live_gemini_available ? "emerald" : "amber"
            }`}
            title="Active Neural Actor Backend"
          >
            {sessionData?.live_gemini_available
              ? `LIVE GEMINI (${sessionData.configured_model})`
              : "OFFLINE SIMULATOR"}
          </span>

          <button
            type="button"
            className="btn btn-ghost-icon"
            onClick={() => {
              const idx = FONT_PRESETS.findIndex((f) => f.id === uiFont);
              const next = FONT_PRESETS[(idx + 1) % FONT_PRESETS.length];
              setUiFont(next.id);
            }}
            title={`Switch Trending Font Pairing (${
              FONT_PRESETS.find((f) => f.id === uiFont)?.title || ""
            })`}
          >
            <Type size={13} aria-hidden="true" />{" "}
            {FONT_PRESETS.find((f) => f.id === uiFont)?.label || "Geist · Space"}
          </button>

          <button
            type="button"
            className="btn btn-ghost-icon"
            onClick={() =>
              setUiTheme((prev) => (prev === "noir" ? "vellum" : "noir"))
            }
            title="Switch between Cyber-Neon Gaming HUD and Holo-Vellum Light HUD"
          >
            {uiTheme === "noir" ? (
              <>
                <SunMedium size={13} aria-hidden="true" /> Holo Vellum
              </>
            ) : (
              <>
                <MoonStar size={13} aria-hidden="true" /> Cyber Dark
              </>
            )}
          </button>

          <button
            type="button"
            className={`btn btn-ghost-icon ${rainEnabled ? "" : "opacity-muted"}`}
            onClick={() => setRainEnabled((v) => !v)}
            aria-pressed={rainEnabled}
            title="Toggle Cyber-Neon Rain FX"
          >
            <CloudRain size={13} aria-hidden="true" /> Rain
          </button>

          <button
            type="button"
            className="btn"
            onClick={() => setShowDossier((v) => !v)}
          >
            <BookOpen size={14} aria-hidden="true" />{" "}
            {showDossier ? "Hide Dossier" : "Case Brief"}
          </button>

          <button
            type="button"
            className="btn btn-danger-outline"
            disabled={busy}
            onClick={handleResetSession}
          >
            <RotateCcw size={14} aria-hidden="true" /> Reset Mystery
          </button>
        </div>
      </header>

      {/* Case Solved Banner */}
      {progress.case_solved_ready && (
        <div className="solved-banner" role="status">
          <CheckCircle2
            size={20}
            aria-hidden="true"
            style={{ color: "var(--verdigris-bright)", flexShrink: 0 }}
          />
          <div>
            <strong>CASE SOLVED — DR. VICTOR HALE EXPOSED!</strong> You shattered
            Dr. Hale&apos;s Conservatory cover story with the Torn Prescription
            Slip, unlocked the Wine Cellar, and recovered the hidden Arsenic Vial
            used to poison Lord Julian Vance at 22:10!
          </div>
        </div>
      )}

      {/* Story Introduction Dossier & 3-Stage Investigation Stepper */}
      {showDossier && sessionData && (
        <section className="dossier-banner" aria-label="Case Dossier">
          <div>
            <div className="dossier-kicker-row">
              <div className="dossier-title">
                ACTIVE QUEST // CASE #VANCE-04 · TACTICAL AI MYSTERY HUD
              </div>
            </div>
            <p className="dossier-text">{sessionData.victim_summary}</p>
            <p className="dossier-text" style={{ marginTop: "0.28rem" }}>
              <strong>Detective Protocol:</strong> Sweep the <strong>Study</strong>{" "}
              for physical evidence, press all 3 suspects, present clues to break
              Layer-3 <code>AUTHORIZED_LIE</code> cover stories and unseal the{" "}
              <strong>Wine Cellar</strong>, or fire the{" "}
              <strong>4 Adversarial Bait Scenarios</strong> to contrast Raw LLM
              hallucinations against LoreLock.
            </p>

            <div className="milestone-progress-track" aria-hidden="true">
              <div
                className="milestone-progress-fill"
                style={{ width: `${(completedMilestones / 3) * 100}%` }}
              />
            </div>

            <div className="milestone-strip" aria-label="Investigation Milestones">
              <div className={`milestone-step ${studySearched ? "done" : ""}`}>
                <span className="milestone-num">01</span>
                <span>Sweep Study &amp; Gather Evidence</span>
              </div>
              <div className={`milestone-step ${cellarOpened ? "done" : ""}`}>
                <span className="milestone-num">02</span>
                <span>Break Alibi &amp; Unseal Cellar</span>
              </div>
              <div className={`milestone-step ${killerExposed ? "done" : ""}`}>
                <span className="milestone-num">03</span>
                <span>Recover Arsenic &amp; Expose Killer</span>
              </div>
            </div>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <span
              className={`pill ${
                progress.wine_cellar_unlocked ? "emerald" : "amber"
              }`}
            >
              {progress.wine_cellar_unlocked ? (
                <Unlock size={12} aria-hidden="true" />
              ) : (
                <Lock size={12} aria-hidden="true" />
              )}
              Wine Cellar:{" "}
              {progress.wine_cellar_unlocked ? "UNLOCKED" : "LOCKED"}
            </span>
            <span className="pill indigo">
              Cover Stories Active: {progress.active_cover_stories_remaining ?? 3}
              /{progress.total_cover_stories ?? 3}
            </span>
          </div>
        </section>
      )}

      {/* Toast Notification */}
      {toast && (
        <div className={`toast-alert ${toast.type}`} role="alert">
          <span style={{ display: "flex", alignItems: "center", gap: 7, minWidth: 0 }}>
            <AlertCircle size={15} aria-hidden="true" style={{ flexShrink: 0 }} />{" "}
            <span>{toast.text}</span>
          </span>
          <button
            type="button"
            className="filter-tag"
            onClick={() => setToast(null)}
          >
            Dismiss
          </button>
        </div>
      )}

      {/* 3-Column Tactical Gaming Mystery HUD */}
      <main className="workspace-grid">
        {/* LEFT COLUMN: Manor Floorplan, Rooms, Clue Inspection & Inventory */}
        <section aria-label="Manor Navigation and Evidence">
          <div className="panel" style={{ "--stagger": 1 }}>
            <div className="panel-header">
              <div className="panel-title">
                <Search
                  size={15}
                  aria-hidden="true"
                  style={{ color: "var(--brass-bright)" }}
                />{" "}
                Manor Locations
              </div>
              <span
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.69rem",
                  color: "var(--ink-muted)",
                }}
              >
                {locations.length || 4} ROOMS
              </span>
            </div>
            <div className="panel-body">
              <ManorBlueprint
                locations={locations}
                selectedRoomId={selectedRoomId}
                scanningRoomId={scanningRoomId}
                gameTime={sessionData?.current_game_time || "22:30"}
                onSelectRoom={setSelectedRoomId}
                onInspectRoom={handleInspectRoom}
              />

              <div className="room-list">
                {locations.map((loc) => (
                  <button
                    key={loc.id}
                    type="button"
                    onClick={() => setSelectedRoomId(loc.id)}
                    className={`room-card ${
                      selectedRoomId === loc.id ? "active" : ""
                    }`}
                  >
                    <div className="room-card-top">
                      <span>{loc.name}</span>
                      <span
                        className={`pill ${
                          loc.is_locked ? "crimson" : "emerald"
                        }`}
                        style={{ padding: "0.08rem 0.44rem", fontSize: "0.63rem" }}
                      >
                        {loc.is_locked ? (
                          <>
                            <Lock size={10} aria-hidden="true" /> LOCKED
                          </>
                        ) : (
                          <>
                            <Unlock size={10} aria-hidden="true" /> OPEN
                          </>
                        )}
                      </span>
                    </div>
                    <div className="room-desc">{loc.description}</div>
                    {loc.occupants.length > 0 && (
                      <div className="room-occupants">
                        Present: {loc.occupants.join(", ")}
                      </div>
                    )}
                  </button>
                ))}
              </div>

              {activeRoom && (
                <div className="selected-room-actions">
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={busy}
                    onClick={() => handleInspectRoom(activeRoom.id)}
                  >
                    <Search size={14} aria-hidden="true" /> Search{" "}
                    {activeRoom.name} for Evidence
                  </button>
                  {activeRoom.items && activeRoom.items.length > 0 && (
                    <div>
                      <div
                        style={{
                          fontFamily: "var(--font-mono)",
                          fontSize: "0.66rem",
                          color: "var(--ink-muted)",
                          marginBottom: 4,
                        }}
                      >
                        SCENE OBJECTS (CLICK TO EXAMINE):
                      </div>
                      <div className="scene-objects-row">
                        {activeRoom.items.map((it) => (
                          <button
                            key={it.id}
                            type="button"
                            disabled={busy}
                            onClick={() =>
                              handleInspectRoom(activeRoom.id, it.id)
                            }
                            className={`scene-object-chip ${
                              it.discovered ? "discovered" : ""
                            }`}
                            title={it.description}
                          >
                            {it.discovered ? (
                              <CheckCircle2 size={11} aria-hidden="true" />
                            ) : (
                              <Search size={11} aria-hidden="true" />
                            )}
                            {it.name}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Evidence Locker & Inventory */}
          <div className="panel" style={{ "--stagger": 2 }}>
            <div className="panel-header">
              <div className="panel-title">
                <Briefcase
                  size={15}
                  aria-hidden="true"
                  style={{ color: "var(--brass-bright)" }}
                />{" "}
                Evidence &amp; Inventory
              </div>
              <div className="segmented-toggle">
                <button
                  type="button"
                  className={`segmented-btn ${
                    leftTab === "clues" ? "active" : ""
                  }`}
                  onClick={() => setLeftTab("clues")}
                >
                  Clues ({clues.filter((c) => c.discovered_by_player).length})
                </button>
                <button
                  type="button"
                  className={`segmented-btn ${
                    leftTab === "inventory" ? "active" : ""
                  }`}
                  onClick={() => setLeftTab("inventory")}
                >
                  Bag ({inventory.length})
                </button>
              </div>
            </div>

            <div className="panel-body">
              {leftTab === "clues" ? (
                <div className="clue-list">
                  {clues.map((clue, clueIdx) => (
                    <div
                      key={clue.fact_id}
                      className={`clue-card ${
                        clue.discovered_by_player ? "" : "undiscovered"
                      }`}
                    >
                      <div className="clue-title-row">
                        <span>{clue.title}</span>
                        <span
                          className={`pill ${
                            clue.discovered_by_player ? "emerald" : "amber"
                          }`}
                          style={{
                            padding: "0.08rem 0.42rem",
                            fontSize: "0.62rem",
                          }}
                        >
                          {clue.discovered_by_player ? "DISCOVERED" : "LOCKED"}
                        </span>
                      </div>
                      <div className="clue-summary">{clue.summary}</div>
                      {clue.discovered_by_player ? (
                        <button
                          type="button"
                          className="btn"
                          style={{ width: "100%", fontSize: "0.74rem" }}
                          disabled={busy}
                          aria-label={`Present to ${
                            activeSuspect.name || "Suspect"
                          }: ${clue.title}`}
                          title={`Confront ${
                            activeSuspect.name || "Suspect"
                          } with ${clue.title}`}
                          onClick={() => handlePresentClue(clue.fact_id)}
                        >
                          Present to {activeSuspect.name || "Suspect"}
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="btn btn-danger-outline"
                          style={{ width: "100%", fontSize: "0.71rem" }}
                          disabled={busy}
                          aria-label={`Test Firewall: Present Undiscovered Clue #${
                            clueIdx + 1
                          }`}
                          onClick={() => handlePresentClue(clue.fact_id)}
                          title="Test Action Mutation Gate blocking an undiscovered secret clue"
                        >
                          Test Firewall: Present Undiscovered Clue
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <div className="clue-list">
                  {inventory.map((item) => (
                    <div key={item.id} className="clue-card">
                      <div className="clue-title-row">
                        <span>{item.name}</span>
                        <span className="pill cyan" style={{ fontSize: "0.62rem" }}>
                          {item.holder}
                        </span>
                      </div>
                      <div className="clue-summary">{item.description}</div>
                      {item.is_clue && (
                        <button
                          type="button"
                          className="btn"
                          style={{ width: "100%", fontSize: "0.74rem" }}
                          disabled={busy}
                          onClick={() => handlePresentClue(item.id)}
                        >
                          Confront {activeSuspect.name} with {item.name}
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>

        {/* CENTER COLUMN: Suspects, Pipeline Telemetry, 4 Bait Scenarios, Interrogation */}
        <section aria-label="Suspect Interrogation Desk">
          <div className="panel" style={{ "--stagger": 2 }}>
            <div className="panel-header">
              <div className="panel-title">
                <UserCheck
                  size={15}
                  aria-hidden="true"
                  style={{ color: "var(--brass-bright)" }}
                />{" "}
                Select Suspect to Interrogate
              </div>
              <span
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.71rem",
                  color: "var(--brass-bright)",
                  whiteSpace: "nowrap",
                  flexShrink: 0,
                }}
              >
                {`Turn #${sessionData?.turn_count ?? 0}`}
              </span>
            </div>

            <div className="panel-body">
              {/* 3 Suspect Cameo Cards */}
              <div className="suspects-row" role="group" aria-label="Suspects">
                {suspects.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setSelectedSuspectId(s.id)}
                    onMouseMove={handleCardMouseMove}
                    className={`suspect-card ${
                      selectedSuspectId === s.id ? "selected" : ""
                    }`}
                  >
                    <div className="suspect-top-row">
                      <div className="suspect-cameo">
                        <SuspectCameoSvg suspectId={s.id} />
                      </div>
                      <div style={{ minWidth: 0 }}>
                        <div className="suspect-name">{s.name}</div>
                        <div className="suspect-role">{s.role}</div>
                      </div>
                    </div>
                    <div className="suspect-personality">{s.personality}</div>
                    <div className="suspect-epistemic-meter">
                      <span>Facts: {s.known_fact_count ?? 0}</span>
                      <span>Quotes: {s.prior_statement_count ?? 0}</span>
                    </div>
                    <div className="suspect-badges">
                      <span className="pill cyan" style={{ fontSize: "0.62rem" }}>
                        At: {s.current_location_name || s.current_location_id}
                      </span>
                      <span
                        className={`pill ${
                          s.active_cover_story_count > 0 ? "amber" : "emerald"
                        }`}
                        style={{ fontSize: "0.62rem" }}
                      >
                        {s.active_cover_story_count > 0
                          ? `${s.active_cover_story_count} Cover ${
                              s.active_cover_story_count === 1
                                ? "Story"
                                : "Stories"
                            }`
                          : "No Active Lie"}
                      </span>
                    </div>
                  </button>
                ))}
              </div>

              {/* Interactive 5-Stage Firewall Pipeline Visualizer */}
              <FirewallPipelineStrip busy={busy} entries={feedEntries} />

              {/* Mode Switcher */}
              <div className="mode-toolbar">
                <div
                  className="segmented-toggle"
                  role="group"
                  aria-label="Engine Mode"
                >
                  <button
                    type="button"
                    className={`segmented-btn ${
                      interrogationMode === "verified" ? "active" : ""
                    }`}
                    onClick={() => setInterrogationMode("verified")}
                  >
                    LoreLock Verified Mode
                  </button>
                  <button
                    type="button"
                    className={`segmented-btn ${
                      interrogationMode === "compare" ? "active" : ""
                    }`}
                    onClick={() => setInterrogationMode("compare")}
                  >
                    A/B Split: Raw vs. LoreLock
                  </button>
                </div>

                {interrogationMode === "compare" && (
                  <select
                    aria-label="Comparison Context Strategy"
                    value={comparisonMode}
                    onChange={(e) => setComparisonMode(e.target.value)}
                    className="noir-select"
                  >
                    <option value="complete_system">
                      Primary: Shared Lore vs. Epistemic Graph
                    </option>
                    <option value="controlled_same_context">
                      Controlled: Identical Epistemic Context
                    </option>
                  </select>
                )}
              </div>

              {/* 4 Preset Contradiction Bait Scenarios */}
              <div style={{ marginTop: "0.78rem" }}>
                <div className="bait-section-head">
                  <span>
                    <Zap
                      size={12}
                      aria-hidden="true"
                      style={{ verticalAlign: "middle", marginRight: 4 }}
                    />
                    4 Adversarial Contradiction Bait Scenarios (Live A/B Test)
                  </span>
                </div>
                <div className="preset-grid">
                  {presets.map((sc, index) => {
                    const targetName =
                      suspects.find((s) => s.id === sc.default_npc_id)?.name ||
                      sc.default_npc_id;
                    return (
                      <button
                        key={sc.scenario_id}
                        type="button"
                        disabled={busy}
                        onClick={() => handleRunPresetScenario(sc)}
                        className="preset-btn"
                        title={sc.description}
                      >
                        <span className="preset-btn-top">
                          <span className="preset-btn-title">
                            {index + 1}. {sc.button_label}
                          </span>
                          <span className="preset-target-tag">
                            {targetName.split(" ").slice(-1)[0]}
                          </span>
                        </span>
                        <span className="preset-btn-rule">{sc.target_rule}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Interrogation Dialogue Feed */}
              <DialogueFeed
                entries={feedEntries}
                selectedSuspectId={selectedSuspectId}
                selectedSuspectName={activeSuspect.name || "Suspect"}
              />

              {/* Suggested Detective Questions */}
              {activeSuspect.suggested_questions && (
                <div className="suggested-chips">
                  {activeSuspect.suggested_questions.map((sq) => (
                    <button
                      key={sq}
                      type="button"
                      disabled={busy}
                      className="chip-btn"
                      onClick={() =>
                        executeQuestion({
                          npcId: activeSuspect.id,
                          question: sq,
                        })
                      }
                    >
                      {sq}
                    </button>
                  ))}
                </div>
              )}

              {/* Free-Text Question Input */}
              <form
                className="question-form"
                onSubmit={(e) => {
                  e.preventDefault();
                  executeQuestion({
                    npcId: activeSuspect.id,
                    question: questionInput,
                  });
                }}
              >
                <input
                  type="text"
                  className="question-input"
                  maxLength={2000}
                  placeholder={`Interrogate ${
                    activeSuspect.name || "suspect"
                  } — press alibis, timelines, or clues...`}
                  value={questionInput}
                  onChange={(e) => setQuestionInput(e.target.value)}
                  disabled={busy}
                />
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={busy || !questionInput.trim()}
                >
                  <Send size={14} aria-hidden="true" />{" "}
                  {busy ? "Verifying..." : "Interrogate"}
                </button>
              </form>
            </div>
          </div>
        </section>

        {/* RIGHT COLUMN: Live Knowledge Graph & Live Contradiction Dashboard */}
        <section
          className="right-column"
          aria-label="Knowledge Graph and Telemetry"
        >
          <div className="panel" style={{ "--stagger": 3 }}>
            <div className="panel-header">
              <div className="segmented-toggle" role="tablist">
                <button
                  type="button"
                  role="tab"
                  aria-selected={rightTab === "graph"}
                  className={`segmented-btn ${
                    rightTab === "graph" ? "active" : ""
                  }`}
                  onClick={() => setRightTab("graph")}
                >
                  <Network
                    size={13}
                    aria-hidden="true"
                    style={{ verticalAlign: "middle", marginRight: 4 }}
                  />
                  Live Knowledge Graph
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={rightTab === "dashboard"}
                  className={`segmented-btn ${
                    rightTab === "dashboard" ? "active" : ""
                  }`}
                  onClick={() => setRightTab("dashboard")}
                >
                  <BarChart3
                    size={13}
                    aria-hidden="true"
                    style={{ verticalAlign: "middle", marginRight: 4 }}
                  />
                  Contradiction Dashboard
                </button>
              </div>
            </div>

            <div className="panel-body">
              {rightTab === "graph" ? (
                <GraphVisualizer
                  graph={sessionData?.graph}
                  selectedSuspectId={selectedSuspectId}
                  recentChangedIds={recentChangedIds}
                />
              ) : (
                <ContradictionDashboard
                  dashboard={sessionData?.dashboard}
                  comparisonMode={comparisonMode}
                  onComparisonModeChange={setComparisonMode}
                  onRunSuite={handleRunFullSuite}
                  busy={busy}
                />
              )}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
