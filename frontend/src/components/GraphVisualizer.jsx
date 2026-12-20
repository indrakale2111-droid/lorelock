import React, { useEffect, useMemo, useRef, useState } from "react";
import { ZoomIn, ZoomOut, RotateCcw, Layers, Eye, Clock } from "lucide-react";

const NODE_TYPE_STYLE = {
  character: {
    fill: "var(--graph-node-char-fill)",
    stroke: "var(--graph-node-char-stroke)",
    badge: "CHAR",
    radius: 21,
  },
  location: {
    fill: "var(--graph-node-loc-fill)",
    stroke: "var(--graph-node-loc-stroke)",
    badge: "ROOM",
    radius: 20,
  },
  item: {
    fill: "var(--graph-node-item-fill)",
    stroke: "var(--graph-node-item-stroke)",
    badge: "ITEM",
    radius: 17,
  },
  fact: {
    fill: "var(--graph-node-fact-fill)",
    stroke: "var(--graph-node-fact-stroke)",
    badge: "FACT",
    radius: 17,
  },
  event: {
    fill: "var(--graph-node-evt-fill)",
    stroke: "var(--graph-node-evt-stroke)",
    badge: "EVT",
    radius: 16,
  },
};

const LAYER_STYLE = {
  world_truth: {
    color: "var(--graph-edge-truth)",
    dash: "none",
    label: "Layer 1: World Truth",
    width: 1.8,
  },
  npc_knowledge: {
    color: "var(--graph-edge-knows)",
    dash: "6 4",
    label: "Layer 2: NPC Knowledge (KNOWS)",
    width: 1.65,
  },
  npc_belief_deception: {
    color: "var(--graph-edge-lie)",
    dash: "4 3",
    label: "Layer 3: Beliefs & Deception",
    width: 2.05,
  },
};

const EDGE_TYPE_STYLE = {
  WAS_AT: { color: "var(--graph-edge-truth)", dash: "none" },
  POSSESSES: { color: "var(--graph-edge-possesses)", dash: "none" },
  LOCATED_IN: { color: "var(--graph-edge-located)", dash: "none" },
  UNLOCKS: { color: "var(--graph-edge-unlocks)", dash: "none" },
  OCCURRED_AT: { color: "var(--graph-edge-occurred)", dash: "none" },
  PARTICIPATED_IN: { color: "var(--graph-edge-participated)", dash: "none" },
  KNOWS: { color: "var(--graph-edge-knows)", dash: "6 4" },
  AUTHORIZED_LIE: { color: "var(--graph-edge-lie)", dash: "5 3" },
  BELIEVES: { color: "var(--graph-edge-believes)", dash: "2 4" },
  STATED_CLAIM: { color: "var(--graph-edge-stated)", dash: "2 3" },
};

const EDGE_TYPES = [
  "ALL",
  "WAS_AT",
  "KNOWS",
  "AUTHORIZED_LIE",
  "BELIEVES",
  "POSSESSES",
  "LOCATED_IN",
  "UNLOCKS",
  "OCCURRED_AT",
  "PARTICIPATED_IN",
  "STATED_CLAIM",
];

const TIME_SLOTS = ["ALL", "21:30", "22:00", "22:10", "22:15", "22:20", "22:30"];

const SECRET_EVENT_FACT_GATE = {
  evt_will_argument: "fact_elena_argument",
  evt_poisoning: "fact_secret_arsenic_vial",
};

const CONCEALED_ITEM_FACT_GATE = {
  item_arsenic_vial: "fact_secret_arsenic_vial",
  item_brass_cellar_key: "fact_hale_stole_cellar_key",
};

function parseMinutes(hhmm) {
  if (!hhmm || typeof hhmm !== "string" || !hhmm.includes(":")) return null;
  const [h, m] = hhmm.split(":").map(Number);
  if (Number.isNaN(h) || Number.isNaN(m)) return null;
  return h * 60 + m;
}

function getCharacterStatusAtSlot(node, slot) {
  if (!node || node.node_type !== "character") return node?.status;
  if (node.status === "dead" && node.death_time) {
    if (slot === "ALL") return "dead";
    const qMin = parseMinutes(slot);
    const dMin = parseMinutes(node.death_time);
    if (qMin !== null && dMin !== null) {
      return qMin >= dMin ? "dead" : "alive";
    }
  }
  return node.status || "alive";
}

function isNodeRedacted(node, nodeMap) {
  if (!node) return false;
  if (node.node_type === "fact") {
    return Boolean(node.is_secret && !node.discovered_by_player);
  }
  if (node.node_type === "event" && node.is_secret) {
    if (node.discovered_by_player) return false;
    const gateFactId = SECRET_EVENT_FACT_GATE[node.id];
    if (gateFactId && nodeMap[gateFactId]?.discovered_by_player) {
      return false;
    }
    return true;
  }
  if (node.node_type === "item") {
    if (node.held_by_player) return false;
    const gateFactId = CONCEALED_ITEM_FACT_GATE[node.id];
    if (gateFactId && !nodeMap[gateFactId]?.discovered_by_player) {
      return true;
    }
  }
  return false;
}

function getRedactedMeta(node) {
  if (node?.node_type === "event") {
    return {
      badge: "EVT?",
      canvasLabel: "Hidden Event",
      inspectorTitle: "[Redacted Secret Event]",
      inspectorId: "event_redacted_until_discovered",
      endpointLabel: "[Guarded Secret Event]",
      summary:
        "Unwitnessed secret occurrence (guarded by LoreLock Firewall until physical evidence is uncovered).",
    };
  }
  if (node?.node_type === "item") {
    return {
      badge: "ITEM?",
      canvasLabel: "Concealed Item",
      inspectorTitle: "[Redacted Concealed Item]",
      inspectorId: "item_redacted_until_discovered",
      endpointLabel: "[Concealed Evidence]",
      summary:
        "Concealed or locked-room physical evidence not yet uncovered by the Detective.",
    };
  }
  return {
    badge: "SEC?",
    canvasLabel: "Hidden Secret",
    inspectorTitle: "[Redacted Secret Fact]",
    inspectorId: "secret_redacted_until_discovered",
    endpointLabel: "[Guarded Secret Fact]",
    summary: "Secret world fact (undiscovered by Detective; guarded by Rule 2).",
  };
}

function formatEndpointLabel(nodeId, nodeMap) {
  const node = nodeMap[nodeId];
  if (!node) return nodeId;
  if (isNodeRedacted(node, nodeMap)) {
    return getRedactedMeta(node).endpointLabel;
  }
  return node.name || shortLabel(node);
}

function isEdgeActiveAtTime(edge, slot) {
  if (slot === "ALL") return true;
  const qMin = parseMinutes(slot);
  if (qMin === null) return true;

  if (edge.edge_type === "KNOWS" || edge.edge_type === "BELIEVES") {
    const since = parseMinutes(edge.since_t);
    return since !== null ? qMin >= since : true;
  }

  if (
    edge.edge_type === "OCCURRED_AT" ||
    edge.edge_type === "PARTICIPATED_IN"
  ) {
    const evMin = parseMinutes(edge.timestamp);
    return evMin !== null ? qMin >= evMin : true;
  }

  if (edge.edge_type === "STATED_CLAIM") {
    const stMin = parseMinutes(edge.game_time);
    return stMin !== null ? qMin >= stMin : true;
  }

  if (edge.t_start) {
    const start = parseMinutes(edge.t_start);
    const end = edge.t_end ? parseMinutes(edge.t_end) : Infinity;
    if (start !== null) {
      return qMin >= start && qMin < end;
    }
  }

  if (edge.since_t) {
    const since = parseMinutes(edge.since_t);
    if (since !== null) {
      return qMin >= since;
    }
  }

  return true;
}

function computeDeterministicLayout(nodes) {
  const width = 660;
  const buckets = {
    character: [],
    location: [],
    event: [],
    item: [],
    fact: [],
  };

  for (const node of nodes) {
    const bucket = buckets[node.node_type] || buckets.fact;
    bucket.push(node);
  }

  const positions = {};

  buckets.character.forEach((n, i) => {
    positions[n.id] = { x: 82, y: 94 + i * 114 };
  });

  buckets.location.forEach((n, i) => {
    positions[n.id] = { x: 242, y: 72 + i * 64 };
  });

  const eventsStartY = Math.max(372, 114 + buckets.location.length * 64);
  buckets.event.forEach((n, i) => {
    positions[n.id] = { x: 242, y: eventsStartY + i * 58 };
  });

  buckets.item.forEach((n, i) => {
    positions[n.id] = { x: 404, y: 78 + i * 82 };
  });

  buckets.fact.forEach((n, i) => {
    positions[n.id] = { x: 568, y: 72 + i * 74 };
  });

  const maxY = Math.max(
    576,
    94 + Math.max(0, buckets.character.length - 1) * 114 + 56,
    eventsStartY + Math.max(0, buckets.event.length - 1) * 58 + 52,
    78 + Math.max(0, buckets.item.length - 1) * 82 + 52,
    72 + Math.max(0, buckets.fact.length - 1) * 74 + 52
  );

  return { width, height: maxY, eventsHeaderY: eventsStartY - 34, positions };
}

function shortLabel(node) {
  if (node.name) {
    return node.name.length > 17 ? `${node.name.slice(0, 16)}…` : node.name;
  }
  const raw = node.id
    .replace(/^(fact_|item_|evt_)/, "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
  return raw.length > 17 ? `${raw.slice(0, 16)}…` : raw;
}

export default function GraphVisualizer({
  graph,
  selectedSuspectId,
  recentChangedIds = [],
}) {
  const [visibleLayers, setVisibleLayers] = useState({
    world_truth: true,
    npc_knowledge: true,
    npc_belief_deception: true,
  });
  const [edgeFilter, setEdgeFilter] = useState("ALL");
  const [timeSlot, setTimeSlot] = useState("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [focusSuspectOnly, setFocusSuspectOnly] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [customOffsets, setCustomOffsets] = useState({});
  const [isDragging, setIsDragging] = useState(false);
  const [hoveredItem, setHoveredItem] = useState(null);
  const [selectedElement, setSelectedElement] = useState(null);

  const canvasWrapRef = useRef(null);
  const svgRef = useRef(null);
  const dragRef = useRef(null);
  const didDragRef = useRef(false);
  const clearDragFlagTimerRef = useRef(null);

  const nodes = graph?.nodes || [];
  const edges = graph?.edges || [];

  const {
    width,
    height,
    eventsHeaderY,
    positions: basePositions,
  } = useMemo(() => computeDeterministicLayout(nodes), [nodes]);

  const positions = useMemo(() => {
    const merged = {};
    for (const [id, pos] of Object.entries(basePositions)) {
      const off = customOffsets[id];
      merged[id] = off ? { x: pos.x + off.dx, y: pos.y + off.dy } : pos;
    }
    return merged;
  }, [basePositions, customOffsets]);

  const nodeMap = useMemo(() => {
    const m = {};
    for (const n of nodes) m[n.id] = n;
    return m;
  }, [nodes]);

  useEffect(() => {
    const el = canvasWrapRef.current;
    if (!el) return undefined;
    const onWheel = (e) => {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      const step = e.deltaY < 0 ? 0.14 : -0.14;
      setZoom((z) => Math.min(2.1, Math.max(0.65, +(z + step).toFixed(2))));
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => {
      el.removeEventListener("wheel", onWheel);
      if (clearDragFlagTimerRef.current) {
        clearTimeout(clearDragFlagTimerRef.current);
      }
    };
  }, []);

  // Always resolve selected node/edge against live graph state; clear if removed on reset
  const activeSelection = useMemo(() => {
    if (!selectedElement) return null;
    if (selectedElement.kind === "node") {
      const liveNode = nodeMap[selectedElement.data.id];
      return liveNode ? { kind: "node", data: liveNode } : null;
    }
    const liveEdge = edges.find(
      (e) =>
        e.source === selectedElement.data.source &&
        e.target === selectedElement.data.target &&
        e.key === selectedElement.data.key
    );
    return liveEdge ? { kind: "edge", data: liveEdge } : null;
  }, [selectedElement, nodeMap, edges]);

  const filteredEdges = useMemo(() => {
    return edges.filter((edge) => {
      const layer = edge.layer || "world_truth";
      if (!visibleLayers[layer]) return false;
      if (edgeFilter !== "ALL" && edge.edge_type !== edgeFilter) return false;
      if (!isEdgeActiveAtTime(edge, timeSlot)) return false;
      if (
        focusSuspectOnly &&
        selectedSuspectId &&
        edge.source !== selectedSuspectId &&
        edge.target !== selectedSuspectId
      ) {
        return false;
      }
      return Boolean(positions[edge.source] && positions[edge.target]);
    });
  }, [
    edges,
    visibleLayers,
    edgeFilter,
    timeSlot,
    focusSuspectOnly,
    selectedSuspectId,
    positions,
  ]);

  const renderedEdges = useMemo(() => {
    const pairCounts = {};
    return filteredEdges.map((edge) => {
      const pairKey =
        edge.source < edge.target
          ? `${edge.source}::${edge.target}`
          : `${edge.target}::${edge.source}`;
      const idx = pairCounts[pairKey] || 0;
      pairCounts[pairKey] = idx + 1;
      return { ...edge, pairOffsetIndex: idx };
    });
  }, [filteredEdges]);

  // 1-hop neighborhood spotlight when hovering
  const neighborSet = useMemo(() => {
    if (hoveredItem?.kind === "node") {
      const set = new Set([hoveredItem.id]);
      for (const e of renderedEdges) {
        if (e.source === hoveredItem.id) set.add(e.target);
        if (e.target === hoveredItem.id) set.add(e.source);
      }
      return set;
    }
    if (hoveredItem?.kind === "edge") {
      return new Set([hoveredItem.edge.source, hoveredItem.edge.target]);
    }
    return null;
  }, [hoveredItem, renderedEdges]);

  const normalizedSearch = searchQuery.trim().toLowerCase();

  const searchMatchedIds = useMemo(() => {
    if (!normalizedSearch) return null;
    const matched = new Set();
    for (const node of nodes) {
      if (isNodeRedacted(node, nodeMap)) continue;
      if (
        (node.name || "").toLowerCase().includes(normalizedSearch) ||
        node.id.toLowerCase().includes(normalizedSearch) ||
        (node.summary || "").toLowerCase().includes(normalizedSearch)
      ) {
        matched.add(node.id);
      }
    }
    return matched;
  }, [nodes, nodeMap, normalizedSearch]);

  const toggleLayer = (layerKey) => {
    setVisibleLayers((prev) => ({ ...prev, [layerKey]: !prev[layerKey] }));
  };

  const getSvgScale = () => {
    const rect = svgRef.current?.getBoundingClientRect?.();
    if (!rect || !rect.width || !rect.height) return { sx: 1, sy: 1 };
    return { sx: width / rect.width, sy: height / rect.height };
  };

  const handleCanvasPointerDown = (e) => {
    if (e.button !== undefined && e.button !== 0) return;
    if (e.target.closest("[data-interactive='true'], button")) return;
    if (clearDragFlagTimerRef.current) {
      clearTimeout(clearDragFlagTimerRef.current);
      clearDragFlagTimerRef.current = null;
    }
    didDragRef.current = false;
    dragRef.current = {
      mode: "pan",
      pointerId: e.pointerId,
      startClientX: e.clientX,
      startClientY: e.clientY,
      originPanX: pan.x,
      originPanY: pan.y,
    };
    setIsDragging(true);
  };

  const handleNodePointerDown = (e, nodeId) => {
    if (e.button !== undefined && e.button !== 0) return;
    e.stopPropagation();
    if (clearDragFlagTimerRef.current) {
      clearTimeout(clearDragFlagTimerRef.current);
      clearDragFlagTimerRef.current = null;
    }
    didDragRef.current = false;
    const existing = customOffsets[nodeId] || { dx: 0, dy: 0 };
    dragRef.current = {
      mode: "node",
      pointerId: e.pointerId,
      nodeId,
      startClientX: e.clientX,
      startClientY: e.clientY,
      originDx: existing.dx,
      originDy: existing.dy,
    };
    setIsDragging(true);
  };

  const handlePointerMove = (e) => {
    const activeDrag = dragRef.current;
    if (!activeDrag) return;
    const rawPxDist = Math.hypot(
      e.clientX - activeDrag.startClientX,
      e.clientY - activeDrag.startClientY
    );
    if (!didDragRef.current && rawPxDist < 3) return;
    if (!didDragRef.current) {
      didDragRef.current = true;
      try {
        canvasWrapRef.current?.setPointerCapture?.(e.pointerId);
      } catch {
        // Synthetic test pointer events may lack an active hardware pointerId
      }
    }

    const { sx, sy } = getSvgScale();
    if (activeDrag.mode === "pan") {
      setPan({
        x: activeDrag.originPanX + (e.clientX - activeDrag.startClientX) * sx,
        y: activeDrag.originPanY + (e.clientY - activeDrag.startClientY) * sy,
      });
      return;
    }
    if (activeDrag.mode === "node") {
      const deltaX = ((e.clientX - activeDrag.startClientX) * sx) / zoom;
      const deltaY = ((e.clientY - activeDrag.startClientY) * sy) / zoom;
      const base = basePositions[activeDrag.nodeId] || { x: 0, y: 0 };
      const rawX = base.x + activeDrag.originDx + deltaX;
      const rawY = base.y + activeDrag.originDy + deltaY;
      const clampedX = Math.max(36, Math.min(width - 36, rawX));
      const clampedY = Math.max(40, Math.min(height - 34, rawY));
      setCustomOffsets((prev) => ({
        ...prev,
        [activeDrag.nodeId]: {
          dx: clampedX - base.x,
          dy: clampedY - base.y,
        },
      }));
    }
  };

  const handlePointerUp = (e) => {
    const activeDrag = dragRef.current;
    if (activeDrag?.pointerId !== undefined) {
      try {
        if (canvasWrapRef.current?.hasPointerCapture?.(e.pointerId)) {
          canvasWrapRef.current.releasePointerCapture(e.pointerId);
        }
      } catch {
        // Ignore if pointer capture was already released
      }
    }
    dragRef.current = null;
    setIsDragging(false);
    if (didDragRef.current) {
      clearDragFlagTimerRef.current = setTimeout(() => {
        didDragRef.current = false;
        clearDragFlagTimerRef.current = null;
      }, 0);
    }
  };

  const resetView = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setCustomOffsets({});
    setTimeSlot("ALL");
    setEdgeFilter("ALL");
    setSearchQuery("");
    setVisibleLayers({
      world_truth: true,
      npc_knowledge: true,
      npc_belief_deception: true,
    });
    setFocusSuspectOnly(false);
  };

  const isSelectedRedacted =
    activeSelection?.kind === "node" &&
    isNodeRedacted(activeSelection.data, nodeMap);
  const selectedRedactedMeta = isSelectedRedacted
    ? getRedactedMeta(activeSelection.data)
    : null;

  return (
    <div>
      {/* Layer Toggles */}
      <div className="graph-toolbar" aria-label="Graph Layer Filters">
        {Object.entries(LAYER_STYLE).map(([key, meta]) => (
          <button
            key={key}
            type="button"
            aria-pressed={visibleLayers[key]}
            onClick={() => toggleLayer(key)}
            className={`filter-tag ${visibleLayers[key] ? "active" : ""}`}
            style={{
              borderColor: visibleLayers[key] ? meta.color : undefined,
            }}
          >
            <Layers
              size={11}
              aria-hidden="true"
              style={{ marginRight: 4, verticalAlign: "middle" }}
            />
            {meta.label}
          </button>
        ))}

        <button
          type="button"
          aria-pressed={focusSuspectOnly}
          className={`filter-tag ${focusSuspectOnly ? "active" : ""}`}
          onClick={() => setFocusSuspectOnly((v) => !v)}
        >
          <Eye
            size={11}
            aria-hidden="true"
            style={{ marginRight: 4, verticalAlign: "middle" }}
          />
          Spotlight Suspect
        </button>
      </div>

      {/* Temporal Murder-Night Scrubber & Node Search */}
      <div className="graph-time-bar" aria-label="Temporal Graph Scrubber">
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 4,
            flexWrap: "wrap",
          }}
        >
          <span
            style={{
              fontFamily: "var(--font-mono)",
              fontSize: "0.65rem",
              color: "var(--brass-bright)",
              marginRight: 2,
              display: "inline-flex",
              alignItems: "center",
              gap: 3,
            }}
          >
            <Clock size={11} aria-hidden="true" /> SLICE:
          </span>
          {TIME_SLOTS.map((slot) => {
            const slotLabel = slot === "ALL" ? "ALL TIMES" : slot;
            return (
              <button
                key={slot}
                type="button"
                aria-pressed={timeSlot === slot}
                title={
                  slot === "ALL"
                    ? "Show edges across all murder-night timestamps"
                    : undefined
                }
                onClick={() => setTimeSlot(slot)}
                className={`filter-tag ${timeSlot === slot ? "active" : ""}`}
                style={{ padding: "0.15rem 0.42rem", fontSize: "0.64rem" }}
              >
                {slotLabel}
              </button>
            );
          })}
        </div>

        <input
          type="search"
          aria-label="Highlight Graph Entity"
          className="graph-search-input"
          placeholder="Find entity / clue..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
      </div>

      {/* Relationship Type Filter Tags */}
      <div className="graph-toolbar" aria-label="Relationship Type Filters">
        {EDGE_TYPES.map((etype) => {
          const es = EDGE_TYPE_STYLE[etype];
          return (
            <button
              key={etype}
              type="button"
              aria-pressed={edgeFilter === etype}
              title={
                etype === "ALL"
                  ? "Show all relationship edge types"
                  : undefined
              }
              onClick={() => setEdgeFilter(etype)}
              className={`filter-tag ${edgeFilter === etype ? "active" : ""}`}
              style={
                es
                  ? {
                      borderLeft: `3px solid ${es.color}`,
                    }
                  : undefined
              }
            >
              {etype}
            </button>
          );
        })}
      </div>

      {/* Kinetic SVG Canvas */}
      <div
        ref={canvasWrapRef}
        className="graph-canvas-wrap"
        onPointerDown={handleCanvasPointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
        onMouseLeave={() => {
          if (!isDragging) setHoveredItem(null);
        }}
        onDoubleClick={(e) => {
          if (!e.target.closest("[data-interactive='true'], button")) {
            setZoom(1);
            setPan({ x: 0, y: 0 });
          }
        }}
        style={{
          cursor: isDragging ? "grabbing" : "grab",
          touchAction: "none",
        }}
      >
        <div className="graph-canvas-header">
          <span className="graph-canvas-caption" aria-hidden="true">
            DRAG NODES OR PAN · DOUBLE-CLICK TO RECENTER · {Math.round(zoom * 100)}%
          </span>
          <div style={{ display: "flex", gap: 4 }}>
            <button
              type="button"
              className="btn graph-ctrl-btn"
              onClick={() =>
                setZoom((z) => Math.min(2.1, +(z + 0.18).toFixed(2)))
              }
              title="Zoom In"
              aria-label="Zoom In Graph"
            >
              <ZoomIn size={13} aria-hidden="true" />
            </button>
            <button
              type="button"
              className="btn graph-ctrl-btn"
              onClick={() =>
                setZoom((z) => Math.max(0.65, +(z - 0.18).toFixed(2)))
              }
              title="Zoom Out"
              aria-label="Zoom Out Graph"
            >
              <ZoomOut size={13} aria-hidden="true" />
            </button>
            <button
              type="button"
              className="btn graph-ctrl-btn"
              onClick={resetView}
              title="Reset Graph View, Filters & Node Positions"
              aria-label="Reset Graph View"
            >
              <RotateCcw size={13} aria-hidden="true" />
            </button>
          </div>
        </div>

        <svg
          ref={svgRef}
          viewBox={`0 0 ${width} ${height}`}
          width="100%"
          style={{
            display: "block",
            width: "100%",
            height: "auto",
            aspectRatio: `${width} / ${height}`,
          }}
          role="img"
          aria-label="Live NetworkX Temporal Knowledge Graph"
        >
          <defs>
            <pattern
              id="graph-holo-grid"
              width="28"
              height="28"
              patternUnits="userSpaceOnUse"
            >
              <path
                d="M 28 0 L 0 0 0 28"
                fill="none"
                stroke="var(--graph-grid-line)"
                strokeWidth="0.7"
              />
            </pattern>
            <marker
              id="arrow-truth"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="5"
              markerHeight="5"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--graph-edge-truth)" />
            </marker>
            <marker
              id="arrow-knows"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="5"
              markerHeight="5"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--graph-edge-knows)" />
            </marker>
            <marker
              id="arrow-lie"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="5"
              markerHeight="5"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--graph-edge-lie)" />
            </marker>
          </defs>

          <rect
            x="0"
            y="0"
            width={width}
            height={height}
            fill="url(#graph-holo-grid)"
            aria-hidden="true"
          />

          <g
            transform={`translate(${width / 2 + pan.x}, ${
              height / 2 + pan.y
            }) scale(${zoom}) translate(${-width / 2}, ${-height / 2})`}
          >
            {/* Column Headers */}
            <g
              aria-hidden="true"
              fontFamily="var(--font-mono)"
              letterSpacing="0.08em"
              fontWeight="700"
            >
              <text
                x="82"
                y="26"
                fill="var(--graph-col-header)"
                fontSize="9.5"
                textAnchor="middle"
              >
                CHARACTERS
              </text>
              <text
                x="242"
                y="26"
                fill="var(--graph-col-header)"
                fontSize="9.5"
                textAnchor="middle"
              >
                LOCATIONS
              </text>
              <rect
                x="212"
                y={eventsHeaderY - 10}
                width="60"
                height="13.5"
                rx="3"
                fill="var(--graph-label-bg)"
              />
              <text
                x="242"
                y={eventsHeaderY}
                fill="var(--graph-col-header)"
                fontSize="9"
                textAnchor="middle"
              >
                EVENTS
              </text>
              <text
                x="404"
                y="26"
                fill="var(--graph-col-header)"
                fontSize="9.5"
                textAnchor="middle"
              >
                ITEMS
              </text>
              <text
                x="568"
                y="26"
                fill="var(--graph-col-header)"
                fontSize="9.5"
                textAnchor="middle"
              >
                FACTS &amp; SECRETS
              </text>
            </g>

            {/* Edges */}
            {renderedEdges.map((edge) => {
              const src = positions[edge.source];
              const dst = positions[edge.target];
              const layerMeta =
                LAYER_STYLE[edge.layer] || LAYER_STYLE.world_truth;
              const edgeStyle = EDGE_TYPE_STYLE[edge.edge_type];
              const isInactiveLie =
                edge.edge_type === "AUTHORIZED_LIE" && edge.active === false;
              const strokeColor = isInactiveLie
                ? "var(--graph-edge-broken-lie)"
                : edgeStyle?.color || layerMeta.color;
              const strokeDash = isInactiveLie
                ? "2 5"
                : edgeStyle?.dash || layerMeta.dash;

              const srcR =
                (
                  NODE_TYPE_STYLE[nodeMap[edge.source]?.node_type] ||
                  NODE_TYPE_STYLE.fact
                ).radius;
              const dstR =
                (
                  NODE_TYPE_STYLE[nodeMap[edge.target]?.node_type] ||
                  NODE_TYPE_STYLE.fact
                ).radius;

              let pathD;
              if (edge.source === edge.target) {
                const loopIdx = edge.pairOffsetIndex || 0;
                const dir = src.x >= 74 ? -1 : 1;
                const startX = src.x + dir * (srcR * 0.68);
                const startY = src.y - srcR * 0.74;
                const endX = src.x + dir * ((dstR + 3.5) * 0.68);
                const endY = src.y + (dstR + 3.5) * 0.74;
                const reach = 34 + loopIdx * 10;
                const spread = 24 + loopIdx * 7;
                const ctrlX = Math.max(
                  8,
                  Math.min(width - 8, src.x + dir * (srcR + reach))
                );
                const c1y = src.y - spread;
                const c2y = src.y + spread;
                pathD = `M ${startX} ${startY} C ${ctrlX} ${c1y}, ${ctrlX} ${c2y}, ${endX} ${endY}`;
              } else {
                const [canonA, canonB] =
                  edge.source < edge.target ? [src, dst] : [dst, src];
                const cdx = canonB.x - canonA.x;
                const cdy = canonB.y - canonA.y;
                const cnorm = Math.hypot(cdx, cdy) || 1;
                const midX = (src.x + dst.x) / 2;
                const midY = (src.y + dst.y) / 2;
                let curveShift =
                  (edge.pairOffsetIndex % 2 === 0 ? 1 : -1) *
                  Math.ceil(edge.pairOffsetIndex / 2) *
                  20;
                if (
                  curveShift === 0 &&
                  Math.abs(src.x - dst.x) < 10 &&
                  Math.abs(src.y - dst.y) > 125
                ) {
                  curveShift = src.x < width / 2 ? 36 : -36;
                }
                const cx = midX - (cdy / cnorm) * curveShift;
                const cy = midY + (cdx / cnorm) * curveShift;

                const startVecX = cx - src.x;
                const startVecY = cy - src.y;
                const startLen = Math.hypot(startVecX, startVecY) || 1;
                const endVecX = dst.x - cx;
                const endVecY = dst.y - cy;
                const endLen = Math.hypot(endVecX, endVecY) || 1;
                const dist = Math.hypot(dst.x - src.x, dst.y - src.y);
                const trim = dist > srcR + dstR + 10;
                const sxPt = trim
                  ? src.x + (startVecX / startLen) * (srcR + 1.5)
                  : src.x;
                const syPt = trim
                  ? src.y + (startVecY / startLen) * (srcR + 1.5)
                  : src.y;
                const exPt = trim
                  ? dst.x - (endVecX / endLen) * (dstR + 3.5)
                  : dst.x;
                const eyPt = trim
                  ? dst.y - (endVecY / endLen) * (dstR + 3.5)
                  : dst.y;
                pathD = `M ${sxPt} ${syPt} Q ${cx} ${cy} ${exPt} ${eyPt}`;
              }

              const markerId =
                edge.layer === "npc_knowledge"
                  ? "url(#arrow-knows)"
                  : edge.layer === "npc_belief_deception"
                  ? "url(#arrow-lie)"
                  : "url(#arrow-truth)";

              const isEdgeFocused =
                hoveredItem?.kind === "edge"
                  ? hoveredItem.edge.key === edge.key &&
                    hoveredItem.edge.source === edge.source
                  : hoveredItem?.kind === "node"
                  ? edge.source === hoveredItem.id ||
                    edge.target === hoveredItem.id
                  : true;

              const baseOpacity = isInactiveLie ? 0.38 : 0.76;
              const isEdgeSearchMatched =
                searchMatchedIds &&
                (searchMatchedIds.has(edge.source) ||
                  searchMatchedIds.has(edge.target));
              const computedOpacity = hoveredItem
                ? isEdgeFocused
                  ? 1
                  : 0.14
                : searchMatchedIds
                ? isEdgeSearchMatched
                  ? 0.96
                  : 0.12
                : baseOpacity;

              const shouldFlow =
                !isInactiveLie &&
                (edge.layer === "npc_knowledge" ||
                  edge.layer === "npc_belief_deception");

              return (
                <g
                  key={`${edge.source}-${edge.target}-${edge.key}`}
                  data-interactive="true"
                  onClick={() =>
                    setSelectedElement({ kind: "edge", data: edge })
                  }
                  onMouseEnter={() => setHoveredItem({ kind: "edge", edge })}
                  onMouseLeave={() => setHoveredItem(null)}
                  style={{ cursor: "pointer" }}
                >
                  <path
                    d={pathD}
                    fill="none"
                    stroke="transparent"
                    strokeWidth="10"
                  />
                  <path
                    d={pathD}
                    fill="none"
                    stroke={strokeColor}
                    strokeWidth={
                      hoveredItem && isEdgeFocused
                        ? layerMeta.width + 0.8
                        : layerMeta.width
                    }
                    strokeDasharray={strokeDash}
                    strokeOpacity={computedOpacity}
                    markerEnd={markerId}
                    className={shouldFlow ? "graph-arc-animated" : undefined}
                  />
                </g>
              );
            })}

            {/* Nodes */}
            {nodes.map((node) => {
              const pos = positions[node.id];
              if (!pos) return null;
              const nstyle =
                NODE_TYPE_STYLE[node.node_type] || NODE_TYPE_STYLE.fact;

              const effectiveStatus = getCharacterStatusAtSlot(node, timeSlot);
              const isDead =
                node.node_type === "character" && effectiveStatus === "dead";
              const isLocked =
                node.node_type === "location" && node.is_locked;
              const redacted = isNodeRedacted(node, nodeMap);
              const redactedMeta = redacted ? getRedactedMeta(node) : null;

              const matchesSearch = Boolean(
                searchMatchedIds && searchMatchedIds.has(node.id)
              );

              const isMutated = recentChangedIds.includes(node.id);
              const isSelectedNode =
                activeSelection?.kind === "node" &&
                activeSelection.data.id === node.id;
              const isHighlighted =
                node.id === selectedSuspectId ||
                isMutated ||
                isSelectedNode ||
                matchesSearch;

              const isDimmedByHover =
                (neighborSet && !neighborSet.has(node.id)) ||
                (normalizedSearch.length > 0 && !matchesSearch);

              const stroke = isDead
                ? "var(--graph-node-dead-stroke)"
                : isLocked
                ? "var(--graph-node-lock-stroke)"
                : redacted
                ? "var(--graph-node-redacted-stroke)"
                : nstyle.stroke;

              const labelText = redacted
                ? redactedMeta.canvasLabel
                : shortLabel(node);
              const pillWidth = Math.max(48, labelText.length * 5.6 + 10);

              return (
                <g
                  key={node.id}
                  transform={`translate(${pos.x}, ${pos.y})`}
                  data-interactive="true"
                  onPointerDown={(e) => handleNodePointerDown(e, node.id)}
                  onClick={() => {
                    if (didDragRef.current) {
                      didDragRef.current = false;
                      return;
                    }
                    setSelectedElement({ kind: "node", data: node });
                  }}
                  onMouseEnter={() =>
                    setHoveredItem({ kind: "node", id: node.id, node })
                  }
                  onMouseLeave={() => setHoveredItem(null)}
                  style={{
                    cursor: "pointer",
                    opacity: isDimmedByHover ? 0.24 : 1,
                    transition: "opacity 0.18s ease",
                  }}
                >
                  {isMutated && (
                    <circle
                      r={nstyle.radius + 9}
                      fill="none"
                      stroke="var(--graph-edge-truth)"
                      strokeWidth="1.7"
                      className="graph-sonar-ring"
                    />
                  )}
                  {isHighlighted && (
                    <circle
                      r={nstyle.radius + 5}
                      fill="none"
                      stroke={
                        matchesSearch
                          ? "var(--graph-edge-truth)"
                          : "var(--border-highlight)"
                      }
                      strokeWidth="1.8"
                      strokeDasharray="3 3"
                    />
                  )}
                  <circle
                    r={nstyle.radius}
                    fill={nstyle.fill}
                    stroke={stroke}
                    strokeWidth={isSelectedNode ? "2.7" : "2"}
                  />
                  <text
                    y="3"
                    fill="var(--graph-node-badge-ink)"
                    fontSize="8.2"
                    fontWeight="700"
                    fontFamily="var(--font-mono)"
                    textAnchor="middle"
                  >
                    {isDead
                      ? "DEAD"
                      : isLocked
                      ? "LOCK"
                      : redacted
                      ? redactedMeta.badge
                      : nstyle.badge}
                  </text>

                  {/* Theme-adaptive backplate behind node label so crossing edges never obscure text */}
                  <rect
                    x={-pillWidth / 2}
                    y={nstyle.radius + 4}
                    width={pillWidth}
                    height="13.5"
                    rx="3"
                    fill="var(--graph-label-bg)"
                    aria-hidden="true"
                  />
                  <text
                    y={nstyle.radius + 13.5}
                    fill={
                      redacted
                        ? "var(--graph-label-muted)"
                        : "var(--graph-label-ink)"
                    }
                    fontSize="9.3"
                    fontWeight="600"
                    textAnchor="middle"
                  >
                    {labelText}
                  </text>
                </g>
              );
            })}
          </g>
        </svg>

        {/* Live Hover HUD */}
        {hoveredItem && (
          <div className="graph-hover-hud" aria-hidden="true">
            {hoveredItem.kind === "node" ? (
              <>
                [{hoveredItem.node.node_type.toUpperCase()}]{" "}
                {isNodeRedacted(hoveredItem.node, nodeMap)
                  ? `${getRedactedMeta(hoveredItem.node).inspectorTitle} (Firewall Guarded)`
                  : hoveredItem.node.name || shortLabel(hoveredItem.node)}{" "}
                · Drag to reposition or click to inspect
              </>
            ) : (
              <>
                {hoveredItem.edge.edge_type} ({hoveredItem.edge.layer}) ·{" "}
                {formatEndpointLabel(hoveredItem.edge.source, nodeMap)} →{" "}
                {formatEndpointLabel(hoveredItem.edge.target, nodeMap)}
              </>
            )}
          </div>
        )}
      </div>

      {/* Summary Counts */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: "0.4rem",
          marginTop: "0.55rem",
          fontSize: "0.71rem",
          fontFamily: "var(--font-mono)",
          color: "var(--ink-secondary)",
        }}
      >
        <span>
          Nodes: <strong>{graph?.summary?.total_nodes ?? nodes.length}</strong>{" "}
          | Visible Edges: <strong>{renderedEdges.length}</strong> /{" "}
          {graph?.summary?.total_edges ?? edges.length}
        </span>
        <span>
          L1: {graph?.summary?.layer_world_truth_edges ?? 0} · L2:{" "}
          {graph?.summary?.layer_npc_knowledge_edges ?? 0} · L3:{" "}
          {graph?.summary?.layer_npc_belief_deception_edges ?? 0}
        </span>
      </div>

      {/* Node / Edge Inspector */}
      <div className="inspector-box" aria-live="polite">
        {!activeSelection ? (
          <div style={{ color: "var(--ink-secondary)" }}>
            Select any <strong>Node</strong> or <strong>Relationship Arc</strong>{" "}
            above (or drag nodes to untangle multi-edges) to inspect
            authoritative timelines, epistemic <code>KNOWS</code> scopes, and{" "}
            <code>AUTHORIZED_LIE</code> cover stories.
          </div>
        ) : activeSelection.kind === "node" ? (
          <div>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginBottom: 4,
                gap: 6,
              }}
            >
              <strong>
                Node:{" "}
                {isSelectedRedacted
                  ? selectedRedactedMeta.inspectorTitle
                  : activeSelection.data.name || activeSelection.data.id}
              </strong>
              <span className="pill cyan" style={{ padding: "0.1rem 0.45rem" }}>
                {activeSelection.data.node_type}
              </span>
            </div>
            <div
              style={{
                fontFamily: "var(--font-mono)",
                fontSize: "0.69rem",
                color: "var(--ink-muted)",
              }}
            >
              ID:{" "}
              {isSelectedRedacted
                ? selectedRedactedMeta.inspectorId
                : activeSelection.data.id}{" "}
              | Layer: {activeSelection.data.layer}
            </div>
            {activeSelection.data.role && (
              <div>
                Role: {activeSelection.data.role} (
                {getCharacterStatusAtSlot(activeSelection.data, timeSlot)}
                {timeSlot !== "ALL" &&
                activeSelection.data.node_type === "character"
                  ? ` @ ${timeSlot}`
                  : ""}
                )
              </div>
            )}
            {activeSelection.data.death_time && (
              <div style={{ color: "var(--oxblood-bright)" }}>
                Time of Death: {activeSelection.data.death_time}
              </div>
            )}
            {!isSelectedRedacted && activeSelection.data.timestamp && (
              <div style={{ color: "var(--brass-bright)" }}>
                Occurred At: {activeSelection.data.timestamp}
              </div>
            )}
            {!isSelectedRedacted && activeSelection.data.occurred_at && (
              <div style={{ color: "var(--brass-bright)" }}>
                Recorded Time: {activeSelection.data.occurred_at}
              </div>
            )}
            {isSelectedRedacted ? (
              <div style={{ marginTop: 4 }}>{selectedRedactedMeta.summary}</div>
            ) : (
              <>
                {activeSelection.data.description && (
                  <div style={{ marginTop: 4 }}>
                    {activeSelection.data.description}
                  </div>
                )}
                {activeSelection.data.summary && (
                  <div style={{ marginTop: 4 }}>
                    {activeSelection.data.summary}
                  </div>
                )}
              </>
            )}
            <div
              style={{
                marginTop: 6,
                fontFamily: "var(--font-mono)",
                fontSize: "0.69rem",
                color: "var(--brass-bright)",
              }}
            >
              Connected Edges:{" "}
              {
                edges.filter(
                  (e) =>
                    e.source === activeSelection.data.id ||
                    e.target === activeSelection.data.id
                ).length
              }
            </div>
          </div>
        ) : (
          <div>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginBottom: 4,
                gap: 6,
              }}
            >
              <strong>Relationship: {activeSelection.data.edge_type}</strong>
              <span
                className="pill indigo"
                style={{ padding: "0.1rem 0.45rem" }}
              >
                {activeSelection.data.layer}
              </span>
            </div>
            <div style={{ fontFamily: "var(--font-mono)", fontSize: "0.7rem" }}>
              {formatEndpointLabel(activeSelection.data.source, nodeMap)} →{" "}
              {formatEndpointLabel(activeSelection.data.target, nodeMap)}
            </div>
            {activeSelection.data.t_start && (
              <div>
                Interval: [{activeSelection.data.t_start},{" "}
                {activeSelection.data.t_end || "present"})
              </div>
            )}
            {activeSelection.data.timestamp && (
              <div>Event Timestamp: {activeSelection.data.timestamp}</div>
            )}
            {activeSelection.data.since_t && (
              <div>
                Known Since: {activeSelection.data.since_t}
                {activeSelection.data.knowledge_source
                  ? ` (via ${activeSelection.data.knowledge_source})`
                  : ""}
              </div>
            )}
            {activeSelection.data.edge_type === "AUTHORIZED_LIE" && (
              <div style={{ marginTop: 4, color: "var(--amber-bright)" }}>
                Cover Story (
                {activeSelection.data.active ? "ACTIVE" : "BROKEN"}): &ldquo;
                {activeSelection.data.statement}&rdquo;
              </div>
            )}
            {activeSelection.data.edge_type === "BELIEVES" && (
              <div style={{ marginTop: 4 }}>
                Belief: &ldquo;{activeSelection.data.statement}&rdquo;
              </div>
            )}
            {activeSelection.data.edge_type === "STATED_CLAIM" && (
              <div style={{ marginTop: 4 }}>
                Logged Turn #{activeSelection.data.turn_number} (
                {activeSelection.data.game_time}): &ldquo;
                {activeSelection.data.statement}&rdquo;
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
