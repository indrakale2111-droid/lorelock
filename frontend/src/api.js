const API_BASE = "";

function formatApiErrorDetail(payload, status) {
  const raw = payload && (payload.detail ?? payload.message);
  if (typeof raw === "string" && raw.trim()) {
    return raw;
  }
  if (Array.isArray(raw) && raw.length > 0) {
    return raw
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          const field = Array.isArray(item.loc)
            ? item.loc.filter((p) => p !== "body").join(".")
            : "";
          const msg = item.msg || item.message || JSON.stringify(item);
          return field ? `${field}: ${msg}` : msg;
        }
        return String(item);
      })
      .join("; ");
  }
  if (raw && typeof raw === "object") {
    return raw.msg || raw.message || JSON.stringify(raw);
  }
  return `HTTP ${status}`;
}

async function requestJson(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    throw new Error(formatApiErrorDetail(payload, response.status));
  }
  return payload;
}

export const lorelockApi = {
  createSession(sessionId = null) {
    return requestJson("/api/session", {
      method: "POST",
      body: JSON.stringify(sessionId ? { session_id: sessionId } : {}),
    });
  },

  getSession(sessionId) {
    return requestJson(`/api/session/${encodeURIComponent(sessionId)}`);
  },

  resetSession(sessionId) {
    return requestJson("/api/session/reset", {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId }),
    });
  },

  interrogate({ sessionId, npcId, question, gameTime = null }) {
    return requestJson("/api/interrogate", {
      method: "POST",
      body: JSON.stringify({
        session_id: sessionId,
        npc_id: npcId,
        question,
        game_time: gameTime,
      }),
    });
  },

  compare({
    sessionId,
    npcId,
    question,
    comparisonMode = "complete_system",
    scenarioId = null,
    commitMutations = true,
  }) {
    return requestJson("/api/compare", {
      method: "POST",
      body: JSON.stringify({
        session_id: sessionId,
        npc_id: npcId,
        question,
        comparison_mode: comparisonMode,
        scenario_id: scenarioId,
        commit_lorelock_mutations: commitMutations,
      }),
    });
  },

  getGraph(sessionId) {
    return requestJson(`/api/graph?session_id=${encodeURIComponent(sessionId)}`);
  },

  getClues(sessionId) {
    return requestJson(`/api/clues?session_id=${encodeURIComponent(sessionId)}`);
  },

  inspectLocation({ sessionId, locationId, itemId = null }) {
    return requestJson("/api/locations/inspect", {
      method: "POST",
      body: JSON.stringify({
        session_id: sessionId,
        location_id: locationId,
        item_id: itemId,
      }),
    });
  },

  presentClue({ sessionId, npcId, clueId }) {
    return requestJson("/api/clues/present", {
      method: "POST",
      body: JSON.stringify({
        session_id: sessionId,
        npc_id: npcId,
        clue_id: clueId,
      }),
    });
  },

  getBenchmark(sessionId) {
    return requestJson(
      `/api/benchmark?session_id=${encodeURIComponent(sessionId)}`
    );
  },

  runBenchmarkSuite({
    sessionId,
    comparisonMode = "complete_system",
    scenarioIds = null,
  }) {
    return requestJson("/api/benchmark/run", {
      method: "POST",
      body: JSON.stringify({
        session_id: sessionId,
        comparison_mode: comparisonMode,
        scenario_ids: scenarioIds,
      }),
    });
  },
};
