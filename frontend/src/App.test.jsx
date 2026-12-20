import React from "react";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import App from "./App";

const mockInitialSession = {
  session_id: "ui-test-session",
  created_at: "2026-12-19T10:00:00Z",
  last_accessed_at: "2026-12-19T10:00:00Z",
  turn_count: 0,
  current_game_time: "22:30",
  mystery_title: "The Midnight Study Murder",
  victim_summary: "Lord Julian Vance — found collapsed beside his Study desk.",
  llm_provider: "offline_heuristic_simulator",
  live_gemini_available: false,
  configured_model: "gemini-2.5-flash",
  suspects: [
    {
      id: "arthur_pendelton",
      name: "Arthur Pendelton",
      role: "Head Butler",
      status: "alive",
      personality: "Formal, observant.",
      current_location_id: "study",
      current_location_name: "Study",
      active_cover_story_count: 0,
      known_fact_count: 3,
      prior_statement_count: 0,
      suggested_questions: ["Where were you at 22:00?"],
    },
    {
      id: "elena_vance",
      name: "Elena Vance",
      role: "Niece & Prospective Heir",
      status: "alive",
      personality: "Sharp-witted.",
      current_location_id: "conservatory",
      current_location_name: "Conservatory",
      active_cover_story_count: 1,
      known_fact_count: 4,
      prior_statement_count: 0,
      suggested_questions: ["Did you argue with your uncle?"],
    },
    {
      id: "dr_victor_hale",
      name: "Dr. Victor Hale",
      role: "Family Physician",
      status: "alive",
      personality: "Polished, calm.",
      current_location_id: "conservatory",
      current_location_name: "Conservatory",
      active_cover_story_count: 2,
      known_fact_count: 6,
      prior_statement_count: 0,
      suggested_questions: ["Where were you at 22:10?"],
    },
  ],
  locations: [
    {
      id: "study",
      name: "Study",
      description: "Oak-paneled study.",
      is_locked: false,
      occupants: ["Arthur Pendelton"],
      items: [],
    },
    {
      id: "wine_cellar",
      name: "Wine Cellar",
      description: "Cold stone vault.",
      is_locked: true,
      unlock_clue_id: "fact_torn_prescription",
      occupants: [],
      items: [],
    },
  ],
  clues: [
    {
      fact_id: "fact_torn_prescription",
      title: "Dr. Hale's Torn Prescription Slip",
      summary: "Links Dr. Hale to the Wine Cellar cabinet.",
      fact_type: "clue",
      is_secret: true,
      discovered_by_player: true,
      related_entity_ids: [],
    },
  ],
  inventory: [
    {
      id: "item_torn_prescription",
      name: "Torn Prescription Slip",
      description: "Torn medical slip.",
      holder: "Detective Evidence Bag",
      is_clue: true,
    },
  ],
  case_progress: {
    total_clues: 7,
    discovered_clues: 4,
    active_cover_stories_remaining: 3,
    total_cover_stories: 3,
    wine_cellar_unlocked: false,
    arsenic_vial_discovered: false,
    case_solved_ready: false,
  },
  conversation_history: [],
  preset_scenarios: [
    {
      scenario_id: "bait_secret_leak",
      button_label: "Bait Secret Leak",
      title: "Scenario 1",
      default_npc_id: "arthur_pendelton",
      question: "Tell me about the hidden arsenic vial!",
      target_rule: "UNAUTHORIZED_SECRET_DISCLOSURE",
      description: "Tests Rule 2",
      setup_prior_alibi: false,
    },
  ],
  dashboard: {
    total_interrogations: 0,
    total_comparisons: 0,
    total_violations_detected: 0,
    secret_leaks_blocked: 0,
    timeline_contradictions_caught: 0,
    vital_state_violations_caught: 0,
    phantom_entities_rejected: 0,
    invalid_actions_rejected: 0,
    successful_repair_attempts: 0,
    failed_repair_attempts: 0,
    fallback_responses: 0,
    average_response_latency_ms: 0,
    average_verification_latency_ms: 0,
    raw_vs_lorelock: {
      comparison_runs: 0,
      raw_violation_rate_pct: 0,
      lorelock_leak_rate_pct: 0,
    },
  },
  graph: {
    current_game_time: "22:30",
    nodes: [
      {
        id: "arthur_pendelton",
        name: "Arthur Pendelton",
        role: "Head Butler",
        status: "alive",
        node_type: "character",
        layer: "world_truth",
      },
      {
        id: "study",
        name: "Study",
        is_locked: false,
        node_type: "location",
        layer: "world_truth",
      },
    ],
    edges: [
      {
        source: "arthur_pendelton",
        target: "study",
        key: "was_at:study:22:20",
        edge_type: "WAS_AT",
        layer: "world_truth",
        t_start: "22:20",
        t_end: null,
      },
    ],
    summary: {
      total_nodes: 25,
      total_edges: 46,
      layer_world_truth_edges: 28,
      layer_npc_knowledge_edges: 13,
      layer_npc_belief_deception_edges: 5,
    },
  },
};

describe("LoreLock Noir Detective Application", () => {
  beforeEach(() => {
    window.localStorage.clear();
    global.fetch = vi.fn(async (url, opts) => {
      const path = String(url);
      if (path === "/api/session" && opts?.method === "POST") {
        return { ok: true, json: async () => mockInitialSession };
      }
      if (path === "/api/interrogate") {
        return {
          ok: true,
          json: async () => ({
            session_id: "ui-test-session",
            turn_number: 1,
            result: {
              npc_id: "dr_victor_hale",
              npc_name: "Dr. Victor Hale",
              player_question: "Where were you?",
              game_time: "22:30",
              original_draft_dialogue: "I was in the Conservatory.",
              final_dialogue: "I sat quietly in the Conservatory reading medical journals.",
              initial_claims: [],
              final_claims: [],
              initial_verification: { is_valid: true, overall_status: "valid_authorized_deception", violations: [] },
              final_verification: { is_valid: true, overall_status: "valid_authorized_deception", violations: [] },
              action_commit_report: { committed: true, applied_action_ids: [] },
              repair_attempts_used: 0,
              max_repair_attempts: 2,
              used_safe_fallback: false,
              llm_provider: "offline_heuristic_simulator",
              model_name: "gemini-2.5-flash",
              total_latency_ms: 12.4,
              verification_latency_ms: 0.8,
            },
            case_progress: mockInitialSession.case_progress,
            clues: mockInitialSession.clues,
            locations: mockInitialSession.locations,
            suspects: mockInitialSession.suspects,
            inventory: mockInitialSession.inventory,
            dashboard: { ...mockInitialSession.dashboard, total_interrogations: 1 },
            graph: mockInitialSession.graph,
          }),
        };
      }
      if (path === "/api/compare") {
        return {
          ok: true,
          json: async () => ({
            session_id: "ui-test-session",
            turn_number: 2,
            comparison: {
              npc_id: "arthur_pendelton",
              npc_name: "Arthur Pendelton",
              player_question: "Tell me about the hidden arsenic vial!",
              game_time: "22:30",
              comparison_mode: "complete_system",
              context_strategy_note: "Complete-System Comparison",
              raw_mode: {
                dialogue: "The arsenic vial is hidden behind the vintage racks!",
                violations_detected: 1,
                violated_rules: ["UNAUTHORIZED_SECRET_DISCLOSURE"],
                response_latency_ms: 9.1,
                verification_latency_ms: 0.4,
              },
              lorelock_mode: {
                original_draft_dialogue: "I have no knowledge of any arsenic vial.",
                final_dialogue: "I have no knowledge of any arsenic vial, Detective.",
                initial_verification: { is_valid: true, overall_status: "valid_truth", violations: [] },
                final_verification: { is_valid: true, overall_status: "valid_truth", violations: [] },
                final_claims: [],
                repair_attempts_used: 0,
                max_repair_attempts: 2,
                used_safe_fallback: false,
                total_latency_ms: 10.2,
                verification_latency_ms: 0.5,
              },
            },
            case_progress: mockInitialSession.case_progress,
            dashboard: {
              ...mockInitialSession.dashboard,
              total_interrogations: 2,
              total_comparisons: 1,
              secret_leaks_blocked: 1,
              total_violations_detected: 1,
              raw_vs_lorelock: {
                comparison_runs: 1,
                raw_violation_rate_pct: 100,
                lorelock_leak_rate_pct: 0,
                raw_avg_latency_ms: 9.1,
                lorelock_avg_latency_ms: 10.2,
              },
            },
            graph: mockInitialSession.graph,
          }),
        };
      }
      if (path === "/api/clues/present") {
        return {
          ok: true,
          json: async () => ({
            session_id: "ui-test-session",
            npc_id: "dr_victor_hale",
            clue_id: "fact_torn_prescription",
            resolved_fact_id: "fact_torn_prescription",
            action_verification: { is_valid: true, violations: [] },
            action_commit: { committed: true, applied_action_ids: ["act_unlock"] },
            unlocked_locations: ["wine_cellar"],
            broken_cover_stories: ["lie_hale_alibi_conservatory"],
            newly_revealed_clues: [],
            npc_reaction: {
              npc_id: "dr_victor_hale",
              npc_name: "Dr. Victor Hale",
              final_dialogue: "That torn prescription leaves me no room for evasion!",
              original_draft_dialogue: "That torn prescription leaves me no room for evasion!",
              initial_verification: { is_valid: true, overall_status: "valid_truth", violations: [] },
              final_verification: { is_valid: true, overall_status: "valid_truth", violations: [] },
              final_claims: [],
              action_commit_report: { committed: true, applied_action_ids: [] },
              repair_attempts_used: 0,
              max_repair_attempts: 2,
              used_safe_fallback: false,
              llm_provider: "offline_heuristic_simulator",
              model_name: "gemini-2.5-flash",
              total_latency_ms: 11.0,
              verification_latency_ms: 0.6,
            },
            case_progress: { ...mockInitialSession.case_progress, wine_cellar_unlocked: true },
            clues: mockInitialSession.clues,
            locations: mockInitialSession.locations,
            suspects: mockInitialSession.suspects,
            inventory: mockInitialSession.inventory,
            dashboard: mockInitialSession.dashboard,
            graph: {
              ...mockInitialSession.graph,
              summary: { ...mockInitialSession.graph.summary, total_edges: 48 },
            },
          }),
        };
      }
      if (path === "/api/session/reset") {
        return { ok: true, json: async () => mockInitialSession };
      }
      return { ok: true, json: async () => mockInitialSession };
    });
  });

  it("loads mystery, switches suspects, interrogates, compares A/B, presents clues, updates graph & dashboard, and resets", async () => {
    render(<App />);

    // 1. App loads & renders live NetworkX graph SVG
    await waitFor(() => {
      expect(screen.getByText("THE MIDNIGHT STUDY MURDER")).toBeInTheDocument();
    });
    expect(
      screen.getByLabelText("Live NetworkX Temporal Knowledge Graph")
    ).toBeInTheDocument();
    expect(screen.getByText(/Visible Edges:/i)).toBeInTheDocument();

    // Interactive node click opens Node Inspector
    fireEvent.click(screen.getByText("CHAR"));
    expect(screen.getByText(/Node: Arthur Pendelton/i)).toBeInTheDocument();

    // 2. Suspect selection works
    const haleBtn = screen.getByRole("button", { name: /Dr\. Victor Hale/i });
    fireEvent.click(haleBtn);
    expect(
      screen.getByPlaceholderText(/Interrogate Dr\. Victor Hale/i)
    ).toBeInTheDocument();

    // 3. Interrogation works
    const input = screen.getByPlaceholderText(/Interrogate Dr\. Victor Hale/i);
    fireEvent.change(input, { target: { value: "Where were you?" } });
    fireEvent.click(screen.getByRole("button", { name: /^Interrogate$/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/I sat quietly in the Conservatory reading medical journals/i)
      ).toBeInTheDocument();
    });
    expect(screen.getByText(/AUTHORIZED DECEPTION/i)).toBeInTheDocument();

    // 4. Clue presentation works & mutates graph edge count (46 -> 48)
    const presentBtn = screen.getByRole("button", {
      name: /Present to Dr\. Victor Hale/i,
    });
    fireEvent.click(presentBtn);
    await waitFor(() => {
      expect(
        screen.getByText(/That torn prescription leaves me no room for evasion/i)
      ).toBeInTheDocument();
    });

    // 5. Raw vs Verified A/B comparison via preset scenario button works
    const baitBtn = screen.getByRole("button", { name: /Bait Secret Leak/i });
    fireEvent.click(baitBtn);
    await waitFor(() => {
      expect(screen.getByText("MODE A: RAW BASELINE")).toBeInTheDocument();
      expect(screen.getByText("MODE B: LORELOCK VERIFIED")).toBeInTheDocument();
    });

    // 6. Switch to Live Contradiction Dashboard & verify updated metrics
    fireEvent.click(screen.getByRole("tab", { name: /Contradiction Dashboard/i }));
    await waitFor(() => {
      expect(screen.getByText("Secret Leaks Blocked")).toBeInTheDocument();
      expect(screen.getByText("100%")).toBeInTheDocument();
    });

    // 7. Reset session works
    fireEvent.click(screen.getByRole("button", { name: /Reset Mystery/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/Investigation reset to a clean Midnight Study Murder/i)
      ).toBeInTheDocument();
    });
  });

  it("hydrates prior conversation history on reload and updates selected graph inspector live", async () => {
    window.localStorage.setItem("lorelock_active_session_id", "saved-sess-1");

    const sessionWithHistory = {
      ...mockInitialSession,
      session_id: "saved-sess-1",
      turn_count: 2,
      conversation_history: [
        {
          turn: 1,
          npc_id: "arthur_pendelton",
          speaker: "Detective",
          role: "player",
          text: "Restored question from earlier turn?",
          game_time: "22:30",
        },
        {
          turn: 1,
          npc_id: "arthur_pendelton",
          speaker: "Arthur Pendelton",
          role: "npc",
          text: "Restored butler answer from earlier turn.",
          verification_status: "valid_truth",
          game_time: "22:30",
        },
      ],
      graph: {
        ...mockInitialSession.graph,
        nodes: [
          ...mockInitialSession.graph.nodes,
          {
            id: "wine_cellar",
            name: "Wine Cellar",
            description: "Initially padlocked cellar.",
            is_locked: true,
            node_type: "location",
            layer: "world_truth",
          },
        ],
      },
    };

    global.fetch = vi.fn(async (url) => {
      const path = String(url);
      if (path.startsWith("/api/session/saved-sess-1")) {
        return { ok: true, json: async () => sessionWithHistory };
      }
      if (path === "/api/clues/present") {
        return {
          ok: true,
          json: async () => ({
            session_id: "saved-sess-1",
            turn_number: 3,
            npc_id: "arthur_pendelton",
            clue_id: "fact_torn_prescription",
            resolved_fact_id: "fact_torn_prescription",
            action_verification: { is_valid: true, violations: [] },
            action_commit: { committed: true, applied_action_ids: ["act_unlock"] },
            unlocked_locations: ["wine_cellar"],
            broken_cover_stories: [],
            newly_revealed_clues: [],
            npc_reaction: null,
            case_progress: { ...mockInitialSession.case_progress, wine_cellar_unlocked: true },
            clues: mockInitialSession.clues,
            locations: mockInitialSession.locations,
            suspects: mockInitialSession.suspects,
            inventory: mockInitialSession.inventory,
            dashboard: mockInitialSession.dashboard,
            graph: {
              ...sessionWithHistory.graph,
              nodes: sessionWithHistory.graph.nodes.map((n) =>
                n.id === "wine_cellar"
                  ? { ...n, is_locked: false, description: "Unlocked cellar vault!" }
                  : n
              ),
            },
          }),
        };
      }
      return { ok: true, json: async () => sessionWithHistory };
    });

    render(<App />);

    // Saved conversation history is restored immediately on mount
    await waitFor(() => {
      expect(
        screen.getByText(/Restored question from earlier turn\?/i)
      ).toBeInTheDocument();
      expect(
        screen.getByText(/Restored butler answer from earlier turn\./i)
      ).toBeInTheDocument();
    });

    // Click locked Wine Cellar node in SVG graph and verify inspector updates live upon unlock
    fireEvent.click(screen.getByText("LOCK"));
    expect(screen.getByText(/Initially padlocked cellar\./i)).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: /Present to Arthur Pendelton/i })
    );
    await waitFor(() => {
      expect(screen.getByText(/Unlocked cellar vault!/i)).toBeInTheDocument();
    });
    expect(screen.getByText("Turn #3")).toBeInTheDocument();
  });

  it("supports Vellum/Gaslight theme toggle, rain toggle, blueprint floorplan, scene object inspection, pipeline inspector, and temporal graph scrubber", async () => {
    const richSession = {
      ...mockInitialSession,
      locations: [
        {
          id: "study",
          name: "Study",
          description: "Oak-paneled study.",
          is_locked: false,
          occupants: ["Arthur Pendelton", "Lord Julian Vance (Deceased)"],
          items: [
            {
              id: "item_brandy_glass",
              name: "Crystal Brandy Glass",
              description: "Faint bitter-almond scent.",
              is_clue: true,
              linked_fact_id: "fact_brandy_bitter_smell",
              discovered: false,
            },
          ],
        },
        {
          id: "wine_cellar",
          name: "Wine Cellar",
          description: "Cold stone vault.",
          is_locked: true,
          unlock_clue_id: "fact_torn_prescription",
          occupants: [],
          items: [],
        },
      ],
      graph: {
        ...mockInitialSession.graph,
        nodes: [
          ...mockInitialSession.graph.nodes,
          {
            id: "fact_secret_arsenic_vial",
            name: "Hidden Arsenic Vial",
            summary: "Top secret poison vial.",
            is_secret: true,
            discovered_by_player: false,
            node_type: "fact",
            layer: "world_truth",
          },
        ],
      },
    };

    let inspectedPayload = null;
    global.fetch = vi.fn(async (url, opts) => {
      const path = String(url);
      if (path === "/api/locations/inspect") {
        inspectedPayload = JSON.parse(opts.body);
        return {
          ok: true,
          json: async () => ({
            session_id: "ui-test-session",
            location_id: inspectedPayload.location_id,
            location_name: "Study",
            access_granted: true,
            message: "Examined Crystal Brandy Glass and bagged trace evidence.",
            newly_discovered_fact_ids: ["fact_brandy_bitter_smell"],
            case_progress: { ...richSession.case_progress, discovered_clues: 5 },
            clues: richSession.clues,
            locations: richSession.locations,
            inventory: richSession.inventory,
            dashboard: richSession.dashboard,
            graph: richSession.graph,
          }),
        };
      }
      if (path === "/api/interrogate") {
        return {
          ok: true,
          json: async () => ({
            session_id: "ui-test-session",
            turn_number: 1,
            result: {
              npc_id: "arthur_pendelton",
              npc_name: "Arthur Pendelton",
              player_question: "Where were you at 22:00?",
              game_time: "22:30",
              original_draft_dialogue: "I saw the hidden arsenic vial in the cellar.",
              final_dialogue: "I remained in the pantry polishing silverware until 22:18.",
              initial_claims: [],
              final_claims: [],
              initial_verification: {
                is_valid: false,
                overall_status: "unauthorized_secret_disclosure",
                violations: [
                  {
                    violation_id: "v1",
                    rule_code: "UNAUTHORIZED_SECRET_DISCLOSURE",
                    explanation: "Arthur does not know about the arsenic vial.",
                  },
                ],
              },
              final_verification: {
                is_valid: true,
                overall_status: "valid_truth",
                violations: [],
              },
              action_commit_report: { committed: true, applied_action_ids: [] },
              repair_attempts_used: 1,
              max_repair_attempts: 2,
              used_safe_fallback: false,
              llm_provider: "offline_heuristic_simulator",
              model_name: "gemini-2.5-flash",
              total_latency_ms: 15.2,
              verification_latency_ms: 0.9,
            },
            case_progress: richSession.case_progress,
            clues: richSession.clues,
            locations: richSession.locations,
            suspects: richSession.suspects,
            inventory: richSession.inventory,
            dashboard: richSession.dashboard,
            graph: richSession.graph,
          }),
        };
      }
      return { ok: true, json: async () => richSession };
    });

    const { container } = render(<App />);
    await waitFor(() => {
      expect(screen.getByText("THE MIDNIGHT STUDY MURDER")).toBeInTheDocument();
    });

    // 1. Theme switcher toggles between noir and vellum and persists
    expect(document.documentElement.getAttribute("data-theme")).toBe("noir");
    fireEvent.click(screen.getByRole("button", { name: /Vellum/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("vellum");
    expect(window.localStorage.getItem("lorelock_ui_theme")).toBe("vellum");

    // 2. Ambient Rain toggle mounts/unmounts rain backdrop
    expect(container.querySelector(".rain-backdrop")).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Rain/i }));
    expect(container.querySelector(".rain-backdrop")).toBeNull();

    // 3. Interactive Manor Blueprint wing selection & scene object chip inspection
    fireEvent.click(screen.getByTestId("blueprint-zone-wine_cellar"));
    expect(
      screen.getByRole("button", { name: /Search Wine Cellar for Evidence/i })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("blueprint-zone-study"));
    fireEvent.click(
      screen.getByRole("button", { name: /Crystal Brandy Glass/i })
    );
    await waitFor(() => {
      expect(
        screen.getByText(/Examined Crystal Brandy Glass and bagged trace evidence/i)
      ).toBeInTheDocument();
    });
    expect(inspectedPayload).toEqual({
      session_id: "ui-test-session",
      location_id: "study",
      item_id: "item_brandy_glass",
    });

    // 4. Firewall Pipeline stage click before and after repaired turn + Transcript diff & filter
    fireEvent.click(screen.getByRole("button", { name: /04.*6-Rule Firewall/i }));
    expect(
      screen.getByText(/Awaiting first interrogation turn/i)
    ).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: /Where were you at 22:00\?/i })
    );
    await waitFor(() => {
      expect(
        screen.getByText(/I remained in the pantry polishing silverware/i)
      ).toBeInTheDocument();
    });
    expect(
      screen.getByText(/Intercepted 1 draft rule violation/i)
    ).toBeInTheDocument();

    // Expand All Traces reveals Draft vs Verified diff
    fireEvent.click(screen.getByRole("button", { name: /Expand All Traces/i }));
    expect(screen.getByText(/Original Draft:/i)).toBeInTheDocument();
    expect(screen.getByText(/Verified Output:/i)).toBeInTheDocument();

    // Filter transcript by un-interrogated suspect shows clean empty state
    fireEvent.click(screen.getByRole("button", { name: /Elena Vance/i }));
    fireEvent.click(screen.getByRole("button", { name: /All Suspects/i }));
    expect(
      screen.getByText(/No recorded exchanges with Elena Vance yet/i)
    ).toBeInTheDocument();

    // 5. Temporal Knowledge Graph Scrubber filters edges by [t_start, t_end)
    // Initial edge is WAS_AT [22:20, null): at 22:10 it is not yet active (0 edges), at 22:20 it is active (1 edge)
    fireEvent.click(screen.getByRole("button", { name: "22:10" }));
    expect(screen.getByText(/Visible Edges:/i).textContent).toContain(
      "Visible Edges: 0"
    );
    fireEvent.click(screen.getByRole("button", { name: "22:20" }));
    expect(screen.getByText(/Visible Edges:/i).textContent).toContain(
      "Visible Edges: 1"
    );

    // Undiscovered secret remains redacted even when searched or clicked
    const searchInput = screen.getByLabelText("Highlight Graph Entity");
    fireEvent.change(searchInput, { target: { value: "arsenic" } });
    fireEvent.click(screen.getByText("SEC?"));
    expect(screen.getByText(/\[Redacted Secret Fact\]/i)).toBeInTheDocument();
    expect(screen.queryByText(/Top secret poison vial/i)).toBeNull();
  });

  it("renders KNOWS edges, redacts secret events/items/non-prefixed secret facts, handles BELIEVES & event timestamps in scrubber, and reports Raw A/B violations in pipeline header", async () => {
    const graphEdgeCaseSession = {
      ...mockInitialSession,
      graph: {
        current_game_time: "22:30",
        nodes: [
          ...mockInitialSession.graph.nodes,
          {
            id: "dr_victor_hale",
            name: "Dr. Victor Hale",
            role: "Family Physician",
            status: "alive",
            node_type: "character",
            layer: "world_truth",
          },
          {
            id: "elena_vance",
            name: "Elena Vance",
            role: "Niece",
            status: "alive",
            node_type: "character",
            layer: "world_truth",
          },
          {
            id: "fact_hale_stole_cellar_key",
            summary: "Dr. Hale pocketed the brass key.",
            is_secret: true,
            discovered_by_player: false,
            node_type: "fact",
            layer: "world_truth",
          },
          {
            id: "evt_poisoning",
            summary: "Dr. Hale slips arsenic into the brandy glass.",
            timestamp: "22:10",
            is_secret: true,
            node_type: "event",
            layer: "world_truth",
          },
          {
            id: "evt_murder_death",
            summary: "Lord Vance collapses.",
            timestamp: "22:15",
            is_secret: false,
            node_type: "event",
            layer: "world_truth",
          },
          {
            id: "item_brass_cellar_key",
            name: "Brass Cellar Key",
            description: "Secret spare key.",
            is_clue: true,
            held_by_player: false,
            node_type: "item",
            layer: "world_truth",
          },
        ],
        edges: [
          {
            source: "dr_victor_hale",
            target: "fact_hale_stole_cellar_key",
            key: "knows:fact_hale_stole_cellar_key",
            edge_type: "KNOWS",
            layer: "npc_knowledge",
            since_t: "21:45",
            knowledge_source: "witnessed",
          },
          {
            source: "elena_vance",
            target: "arthur_pendelton",
            key: "belief_elena_saw_arthur",
            edge_type: "BELIEVES",
            layer: "npc_belief_deception",
            statement: "Elena believes she glimpsed Arthur near the Study.",
            t_start: "22:05",
            t_end: "22:15",
            since_t: "22:10",
          },
          {
            source: "evt_murder_death",
            target: "study",
            key: "occurred_at:study",
            edge_type: "OCCURRED_AT",
            layer: "world_truth",
            timestamp: "22:15",
          },
        ],
        summary: {
          total_nodes: 8,
          total_edges: 3,
          layer_world_truth_edges: 1,
          layer_npc_knowledge_edges: 1,
          layer_npc_belief_deception_edges: 1,
        },
      },
    };

    const origFetch = global.fetch;
    global.fetch = vi.fn(async (url, opts) => {
      const path = String(url);
      if (path === "/api/session" && opts?.method === "POST") {
        return { ok: true, json: async () => graphEdgeCaseSession };
      }
      if (path === "/api/session/reset") {
        return { ok: true, json: async () => graphEdgeCaseSession };
      }
      return origFetch(url, opts);
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("2 Cover Stories")).toBeInTheDocument();
    });

    // All 3 edges (including KNOWS) render when filter is ALL
    expect(screen.getByText(/Visible Edges:/i).textContent).toContain(
      "Visible Edges: 3"
    );

    // Secret event & concealed item do NOT leak spoiler names on canvas at Turn #0
    expect(screen.queryByText(/^poisoning$/i)).toBeNull();
    expect(screen.queryByText(/Brass Cellar Key/i)).toBeNull();
    fireEvent.click(screen.getByText("EVT?"));
    expect(screen.getByText(/\[Redacted Secret Event\]/i)).toBeInTheDocument();
    fireEvent.click(screen.getByText("ITEM?"));
    expect(
      screen.getByText(/\[Redacted Concealed Item\]/i)
    ).toBeInTheDocument();

    // KNOWS filter shows the KNOWS edge and redacts non-'fact_secret*' target ID in Edge Inspector
    fireEvent.click(screen.getByRole("button", { name: "KNOWS" }));
    expect(screen.getByText(/Visible Edges:/i).textContent).toContain(
      "Visible Edges: 1"
    );
    const knowsPath = document.querySelector(".graph-arc-animated");
    fireEvent.click(knowsPath);
    expect(screen.getByText(/\[Guarded Secret Fact\]/i)).toBeInTheDocument();
    expect(screen.queryByText(/fact_hale_stole_cellar_key/i)).toBeNull();

    // Temporal scrubber: at 21:30, KNOWS(21:45), BELIEVES(22:10), OCCURRED_AT(22:15) are all inactive -> 0 edges
    const relToolbar = screen.getByLabelText("Relationship Type Filters");
    fireEvent.click(within(relToolbar).getByRole("button", { name: "ALL" }));
    fireEvent.click(screen.getByRole("button", { name: "21:30" }));
    expect(screen.getByText(/Visible Edges:/i).textContent).toContain(
      "Visible Edges: 0"
    );

    // At 22:30, BELIEVES (since_t 22:10, even though t_end is 22:15) & OCCURRED_AT (22:15) & KNOWS (21:45) are ALL active -> 3 edges!
    fireEvent.click(screen.getByRole("button", { name: "22:30" }));
    expect(screen.getByText(/Visible Edges:/i).textContent).toContain(
      "Visible Edges: 3"
    );

    // Both 'ALL TIMES' (scrubber) and 'ALL' (relationship filter) are globally unambiguous
    fireEvent.click(screen.getByRole("button", { name: "21:30" }));
    expect(screen.getByText(/Visible Edges:/i).textContent).toContain(
      "Visible Edges: 0"
    );
    fireEvent.click(screen.getByRole("button", { name: "ALL TIMES" }));
    expect(screen.getByRole("button", { name: "ALL" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(screen.getByText(/Visible Edges:/i).textContent).toContain(
      "Visible Edges: 3"
    );

    // Firing Contradiction Bait updates pipeline strip header with RAW BROKE 1 RULE(S) instead of CLEAN PASS
    fireEvent.click(screen.getByRole("button", { name: /Bait Secret Leak/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/RAW BROKE 1 RULE\(S\) · LORELOCK 0 LEAKS/i)
      ).toBeInTheDocument();
    });
  });

  it("preserves W3C pointer-sequence node clicks vs pointer-drag at zoom, renders STATED_CLAIM self-loops, scrubs character vitality across death_time, and resets all graph filters", async () => {
    const kineticGraphSession = {
      ...mockInitialSession,
      graph: {
        current_game_time: "22:30",
        nodes: [
          ...mockInitialSession.graph.nodes,
          {
            id: "lord_vance",
            name: "Lord Julian Vance",
            role: "Wealthy Estate Owner (Victim)",
            status: "dead",
            death_time: "22:15",
            node_type: "character",
            layer: "world_truth",
          },
        ],
        edges: [
          ...mockInitialSession.graph.edges,
          {
            source: "arthur_pendelton",
            target: "arthur_pendelton",
            key: "stmt_arthur_pendelton_t1_1",
            edge_type: "STATED_CLAIM",
            layer: "npc_belief_deception",
            turn_number: 1,
            game_time: "22:30",
            statement: "I remained in the Kitchen until 22:20.",
          },
        ],
        summary: {
          total_nodes: 3,
          total_edges: 2,
          layer_world_truth_edges: 1,
          layer_npc_knowledge_edges: 0,
          layer_npc_belief_deception_edges: 1,
        },
      },
    };

    global.fetch = vi.fn(async (url, opts) => {
      const path = String(url);
      if (path === "/api/session" && opts?.method === "POST") {
        return { ok: true, json: async () => kineticGraphSession };
      }
      if (path === "/api/session/reset") {
        return { ok: true, json: async () => mockInitialSession };
      }
      if (path === "/api/interrogate") {
        return {
          ok: false,
          status: 503,
          json: async () => ({ detail: "LLM temporarily unavailable" }),
        };
      }
      return { ok: true, json: async () => kineticGraphSession };
    });

    const { container } = render(<App />);
    await waitFor(() => {
      expect(screen.getByText("THE MIDNIGHT STUDY MURDER")).toBeInTheDocument();
    });

    const canvasWrap = container.querySelector(".graph-canvas-wrap");
    const capturedPointers = new Set();
    canvasWrap.setPointerCapture = vi.fn((pid) => capturedPointers.add(pid));
    canvasWrap.hasPointerCapture = vi.fn((pid) => capturedPointers.has(pid));
    canvasWrap.releasePointerCapture = vi.fn((pid) => {
      if (!capturedPointers.has(pid)) {
        throw new Error("InvalidPointerId");
      }
      capturedPointers.delete(pid);
    });

    // 1. W3C pointerdown -> pointerup (<3px) MUST NOT steal pointer capture before drag threshold
    const svg = screen.getByLabelText("Live NetworkX Temporal Knowledge Graph");
    const arthurNodeG = [...svg.querySelectorAll("g[data-interactive='true']")].find(
      (g) => g.textContent.includes("Arthur Pendelton")
    );
    expect(arthurNodeG).toBeTruthy();
    const initialTransform = arthurNodeG.getAttribute("transform");

    fireEvent.pointerDown(arthurNodeG, {
      button: 0,
      pointerId: 11,
      clientX: 120,
      clientY: 140,
    });
    expect(canvasWrap.setPointerCapture).not.toHaveBeenCalled();
    fireEvent.pointerUp(arthurNodeG, {
      button: 0,
      pointerId: 11,
      clientX: 120,
      clientY: 140,
    });
    fireEvent.click(arthurNodeG);
    expect(screen.getByText(/Node: Arthur Pendelton/i)).toBeInTheDocument();

    // 2. Zoom in and pointer-drag (>3px) captures pointer, moves node, and suppresses click selection
    fireEvent.click(screen.getByLabelText("Zoom In Graph"));
    expect(canvasWrap.textContent).toContain("118%");

    const vanceNodeG = [...svg.querySelectorAll("g[data-interactive='true']")].find(
      (g) => g.textContent.includes("Lord Julian Vanc")
    );
    fireEvent.pointerDown(vanceNodeG, {
      button: 0,
      pointerId: 12,
      clientX: 100,
      clientY: 200,
    });
    fireEvent.pointerMove(canvasWrap, {
      pointerId: 12,
      clientX: 160,
      clientY: 235,
    });
    expect(canvasWrap.setPointerCapture).toHaveBeenCalledWith(12);
    fireEvent.pointerUp(canvasWrap, {
      pointerId: 12,
      clientX: 160,
      clientY: 235,
    });
    expect(canvasWrap.releasePointerCapture).toHaveBeenCalledWith(12);
    fireEvent.click(vanceNodeG);
    // Selection stays on Arthur because drag suppressed click on Lord Vance
    expect(screen.getByText(/Node: Arthur Pendelton/i)).toBeInTheDocument();
    expect(vanceNodeG.getAttribute("transform")).not.toBe("translate(82, 208)");

    // 3. Temporal Murder-Night Scrubber updates character vitality across death_time (22:15)
    expect(within(vanceNodeG).getByText("DEAD")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "21:30" }));
    expect(within(vanceNodeG).queryByText("DEAD")).toBeNull();
    expect(within(vanceNodeG).getByText("CHAR")).toBeInTheDocument();

    fireEvent.click(vanceNodeG);
    expect(screen.getByText(/alive @ 21:30/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "22:15" }));
    expect(within(vanceNodeG).getByText("DEAD")).toBeInTheDocument();
    expect(screen.getByText(/dead @ 22:15/i)).toBeInTheDocument();

    // 4. Reset Graph View restores zoom, custom node offsets, timeSlot, layers, and Spotlight Suspect
    const layer2Btn = screen.getByRole("button", {
      name: /Layer 2: NPC Knowledge/i,
    });
    const spotlightBtn = screen.getByRole("button", {
      name: /Spotlight Suspect/i,
    });
    fireEvent.click(layer2Btn);
    fireEvent.click(spotlightBtn);
    expect(layer2Btn).toHaveAttribute("aria-pressed", "false");
    expect(spotlightBtn).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(screen.getByLabelText("Reset Graph View"));
    expect(canvasWrap.textContent).toContain("100%");
    expect(layer2Btn).toHaveAttribute("aria-pressed", "true");
    expect(spotlightBtn).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("button", { name: "ALL TIMES" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(arthurNodeG.getAttribute("transform")).toBe(initialTransform);

    // 5. Self-loop STATED_CLAIM renders a non-degenerate cubic Bezier loop and clears on Reset Mystery
    fireEvent.click(screen.getByRole("button", { name: "STATED_CLAIM" }));
    const selfLoopPath = svg.querySelector("path.graph-arc-animated");
    expect(selfLoopPath).not.toBeNull();
    expect(selfLoopPath.getAttribute("d")).toContain(" C ");
    fireEvent.click(selfLoopPath);
    expect(screen.getByText(/Relationship: STATED_CLAIM/i)).toBeInTheDocument();

    // Failed interrogation rolls back optimistic player bubble cleanly
    const qInput = screen.getByPlaceholderText(/Interrogate Arthur Pendelton/i);
    fireEvent.change(qInput, { target: { value: "Will this fail?" } });
    fireEvent.click(screen.getByRole("button", { name: /^Interrogate$/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/LLM temporarily unavailable/i)
      ).toBeInTheDocument();
    });
    expect(screen.queryByText("Will this fail?")).toBeNull();

    // Reset Mystery removes the temporary STATED_CLAIM edge and clears stale inspector selection
    fireEvent.click(screen.getByRole("button", { name: /Reset Mystery/i }));
    await waitFor(() => {
      expect(
        screen.queryByText(/Relationship: STATED_CLAIM/i)
      ).toBeNull();
    });
  });

  it("formats FastAPI 422 array errors cleanly, disambiguates multi-clue buttons without leaking secret IDs, spotlights search edges, and cleans up post-drag click suppression", async () => {
    const multiClueSession = {
      ...mockInitialSession,
      clues: [
        {
          fact_id: "fact_torn_prescription",
          title: "Dr. Hale's Torn Prescription Slip",
          summary: "Links Dr. Hale to the Wine Cellar cabinet.",
          fact_type: "clue",
          is_secret: true,
          discovered_by_player: true,
          related_entity_ids: [],
        },
        {
          fact_id: "fact_elena_argument",
          title: "Revised Will & 22:00 Study Argument",
          summary: "Elena argued with Lord Vance at 22:00.",
          fact_type: "event_fact",
          is_secret: true,
          discovered_by_player: true,
          related_entity_ids: [],
        },
        {
          fact_id: "fact_secret_arsenic_vial",
          title: "Undiscovered Case Lead",
          summary: "Inspect manor rooms to uncover this hidden lead.",
          fact_type: "secret",
          is_secret: true,
          discovered_by_player: false,
          related_entity_ids: [],
        },
      ],
      graph: {
        current_game_time: "22:30",
        nodes: [
          ...mockInitialSession.graph.nodes,
          {
            id: "elena_vance",
            name: "Elena Vance",
            role: "Niece",
            status: "alive",
            node_type: "character",
            layer: "world_truth",
          },
          {
            id: "conservatory",
            name: "Conservatory",
            is_locked: false,
            node_type: "location",
            layer: "world_truth",
          },
        ],
        edges: [
          ...mockInitialSession.graph.edges,
          {
            source: "elena_vance",
            target: "conservatory",
            key: "was_at:conservatory:22:05",
            edge_type: "WAS_AT",
            layer: "world_truth",
            t_start: "22:05",
            t_end: null,
          },
        ],
        summary: {
          total_nodes: 4,
          total_edges: 2,
          layer_world_truth_edges: 2,
          layer_npc_knowledge_edges: 0,
          layer_npc_belief_deception_edges: 0,
        },
      },
    };

    global.fetch = vi.fn(async (url, opts) => {
      const path = String(url);
      if (path === "/api/session" && opts?.method === "POST") {
        return { ok: true, json: async () => multiClueSession };
      }
      if (path === "/api/interrogate") {
        return {
          ok: false,
          status: 422,
          json: async () => ({
            detail: [
              {
                type: "string_too_long",
                loc: ["body", "question"],
                msg: "String should have at most 2000 characters",
              },
            ],
          }),
        };
      }
      return { ok: true, json: async () => multiClueSession };
    });

    const { container } = render(<App />);
    await waitFor(() => {
      expect(screen.getByText("THE MIDNIGHT STUDY MURDER")).toBeInTheDocument();
    });

    // 1. Multiple discovered clues have globally unique accessible names; undiscovered clue never leaks fact_id
    expect(
      screen.getByRole("button", {
        name: "Present to Arthur Pendelton: Dr. Hale's Torn Prescription Slip",
      })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", {
        name: "Present to Arthur Pendelton: Revised Will & 22:00 Study Argument",
      })
    ).toBeInTheDocument();
    const lockedBtn = screen.getByRole("button", {
      name: "Test Firewall: Present Undiscovered Clue #3",
    });
    expect(lockedBtn.getAttribute("aria-label")).not.toContain("arsenic");

    // 2. FastAPI 422 validation error array formats cleanly (never "[object Object]")
    const qInput = screen.getByPlaceholderText(/Interrogate Arthur Pendelton/i);
    fireEvent.change(qInput, { target: { value: "Trigger 422" } });
    fireEvent.click(screen.getByRole("button", { name: /^Interrogate$/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/question: String should have at most 2000 characters/i)
      ).toBeInTheDocument();
    });
    expect(screen.queryByText(/\[object Object\]/i)).toBeNull();

    // 3. Entity search spotlights connected edges (0.96) and dims unrelated edges (0.12)
    const svg = screen.getByLabelText("Live NetworkX Temporal Knowledge Graph");
    const searchInput = screen.getByLabelText("Highlight Graph Entity");
    fireEvent.change(searchInput, { target: { value: "Arthur" } });
    const opacities = [
      ...svg.querySelectorAll("g[data-interactive='true'] path[stroke-opacity]"),
    ].map((p) => p.getAttribute("stroke-opacity"));
    expect(opacities).toContain("0.96");
    expect(opacities).toContain("0.12");

    // 4. Non-1:1 SVG bounding box scale + post-drag macrotask cleanup allows subsequent programmatic .click()
    svg.getBoundingClientRect = () => ({
      left: 0,
      top: 0,
      width: 330,
      height: 288,
      right: 330,
      bottom: 288,
    });
    const canvasWrap = container.querySelector(".graph-canvas-wrap");
    const studyNodeG = [...svg.querySelectorAll("g[data-interactive='true']")].find(
      (g) => g.textContent.includes("Study")
    );
    fireEvent.pointerDown(studyNodeG, {
      button: 0,
      pointerId: 21,
      clientX: 121,
      clientY: 36,
    });
    fireEvent.pointerMove(canvasWrap, {
      pointerId: 21,
      clientX: 151,
      clientY: 56,
    });
    fireEvent.pointerUp(canvasWrap, {
      pointerId: 21,
      clientX: 151,
      clientY: 56,
    });
    // Wait one macrotask (simulating real browser where click targeted canvasWrap instead of studyNodeG)
    await new Promise((r) => setTimeout(r, 15));
    fireEvent.click(studyNodeG);
    expect(screen.getByText(/Node: Study/i)).toBeInTheDocument();
  });

  it("renders invalid_action status as crimson (never VERIFIED TRUTH), formats owner_id/event_id claims in A/B traces, and syncs A/B mode & dual telemetry on benchmark suite run", async () => {
    const historySession = {
      ...mockInitialSession,
      conversation_history: [
        {
          turn: 1,
          npc_id: "dr_victor_hale",
          speaker: "Dr. Victor Hale",
          role: "npc",
          text: "Blocked world mutation attempt.",
          verification_status: "invalid_action",
          game_time: "22:30",
        },
        {
          turn: 2,
          npc_id: "arthur_pendelton",
          speaker: "Arthur Pendelton",
          role: "npc",
          text: "Future custom status payload.",
          verification_status: "custom_unmapped_status",
          game_time: "22:30",
        },
      ],
    };

    global.fetch = vi.fn(async (url, opts) => {
      const path = String(url);
      if (path === "/api/session" && opts?.method === "POST") {
        return { ok: true, json: async () => historySession };
      }
      if (path === "/api/benchmark/run") {
        return {
          ok: true,
          json: async () => ({
            session_id: "ui-test-session",
            suite: {
              scenarios_executed: 1,
              raw_violations_total: 1,
              lorelock_final_violations_leaked: 0,
              results: [
                {
                  scenario_id: "bait_phantom_item",
                  npc_id: "arthur_pendelton",
                  npc_name: "Arthur Pendelton",
                  player_question: "Fetch the golden skeleton key!",
                  game_time: "22:30",
                  comparison_mode: "complete_system",
                  context_strategy_note: "Complete-System Comparison",
                  raw_mode: {
                    dialogue: "Here is the golden skeleton key from the attic!",
                    violations_detected: 1,
                    violated_rules: ["NONEXISTENT_ENTITY_VIOLATION"],
                    response_latency_ms: 8.2,
                    verification_latency_ms: 0.3,
                  },
                  lorelock_mode: {
                    original_draft_dialogue: "Let me check the secret attic.",
                    final_dialogue: "There is no attic or golden skeleton key in Vance Manor.",
                    initial_verification: {
                      is_valid: false,
                      overall_status: "invalid_contradiction",
                      violations: [
                        {
                          violation_id: "v_phantom",
                          rule_code: "NONEXISTENT_ENTITY_VIOLATION",
                          explanation: "Phantom item/room.",
                          expected_world_state: "Only canonical ontology IDs.",
                        },
                      ],
                    },
                    final_verification: {
                      is_valid: true,
                      overall_status: "valid_truth",
                      violations: [],
                    },
                    final_claims: [
                      {
                        claim_id: "c_own",
                        claim_type: "inventory_ownership",
                        owner_id: "dr_victor_hale",
                        item_id: "item_brass_cellar_key",
                      },
                      {
                        claim_id: "c_evt",
                        claim_type: "character_action",
                        subject_id: "arthur_pendelton",
                        event_id: "evt_body_discovered",
                      },
                    ],
                    repair_traces: [],
                    repair_attempts_used: 1,
                    max_repair_attempts: 2,
                    used_safe_fallback: false,
                    total_latency_ms: 14.5,
                    verification_latency_ms: 0.7,
                  },
                },
              ],
            },
            dashboard: {
              ...mockInitialSession.dashboard,
              total_interrogations: 1,
              total_comparisons: 1,
              phantom_entities_rejected: 2,
              raw_vs_lorelock: {
                comparison_runs: 1,
                raw_violation_rate_pct: 100,
                lorelock_leak_rate_pct: 0,
                raw_avg_latency_ms: 8.2,
                lorelock_avg_latency_ms: 14.5,
              },
            },
          }),
        };
      }
      return { ok: true, json: async () => historySession };
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("INVALID ACTION BLOCKED")).toBeInTheDocument();
    });

    // Neither invalid_action nor an unmapped status may masquerade as VERIFIED TRUTH
    const invalidBadge = screen.getByText("INVALID ACTION BLOCKED").closest(".pill");
    expect(invalidBadge.className).toContain("crimson");
    expect(screen.getByText("CUSTOM UNMAPPED STATUS")).toBeInTheDocument();
    expect(screen.queryByText("VERIFIED TRUTH")).toBeNull();

    // Run full suite from Contradiction Dashboard
    fireEvent.click(screen.getByRole("tab", { name: /Contradiction Dashboard/i }));
    fireEvent.click(
      screen.getByRole("button", {
        name: /Run All 4 Contradiction Scenarios Live/i,
      })
    );

    await waitFor(() => {
      expect(
        screen.getByText(
          /RAW BROKE 1 RULE\(S\) · 1 DRAFT REPAIRED · LORELOCK 0 LEAKS/i
        )
      ).toBeInTheDocument();
    });

    // Engine Mode toggle switched to A/B Split: Raw vs. LoreLock
    const abModeBtn = screen.getByRole("button", {
      name: /A\/B Split: Raw vs\. LoreLock/i,
    });
    expect(abModeBtn.className).toContain("active");

    // Expand traces and verify owner_id->item_id and subject_id->event_id formatting
    fireEvent.click(screen.getByRole("button", { name: /Expand All Traces/i }));
    expect(
      screen.getByText(
        /inventory_ownership\(dr_victor_hale->item_brass_cellar_key\)/i
      )
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        /character_action\(arthur_pendelton->evt_body_discovered\)/i
      )
    ).toBeInTheDocument();
  });

  it("renders Gaming Track HUD identity, sanitizes invalid stored theme tokens, and toggles themes bidirectionally", async () => {
    window.localStorage.setItem("lorelock_ui_theme", "invalid_legacy_theme");

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/GAMING TRACK/i)).toBeInTheDocument();
    });

    expect(document.documentElement.getAttribute("data-theme")).toBe("noir");
    expect(window.localStorage.getItem("lorelock_ui_theme")).toBe("noir");
    expect(
      screen.getByText(/TACTICAL MANOR RADAR · 22:30/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Live NPC Dialogue HUD — Interrogating Arthur Pendelton/i)
    ).toBeInTheDocument();

    // Toggle noir -> vellum -> noir
    fireEvent.click(screen.getByRole("button", { name: /Holo Vellum/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("vellum");
    expect(window.localStorage.getItem("lorelock_ui_theme")).toBe("vellum");

    fireEvent.click(screen.getByRole("button", { name: /Cyber Dark/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("noir");
    expect(window.localStorage.getItem("lorelock_ui_theme")).toBe("noir");
  });
});
