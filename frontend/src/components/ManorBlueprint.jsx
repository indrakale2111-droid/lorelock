import React from "react";
import { Compass } from "lucide-react";

const FLOORPLAN_ZONES = {
  study: {
    x: 14,
    y: 14,
    w: 124,
    h: 74,
    code: "WING-NW",
    subtitle: "Crime Scene",
  },
  conservatory: {
    x: 150,
    y: 14,
    w: 124,
    h: 74,
    code: "WING-NE",
    subtitle: "Glass Atrium",
  },
  kitchen: {
    x: 14,
    y: 100,
    w: 124,
    h: 74,
    code: "WING-SW",
    subtitle: "Service Hall",
  },
  wine_cellar: {
    x: 150,
    y: 100,
    w: 124,
    h: 74,
    code: "VAULT-SE",
    subtitle: "Sub-Cellar",
  },
};

function initialsForOccupant(name) {
  const clean = name.replace(/\s*\(Deceased\)/i, "").trim();
  const deceased = /\(Deceased\)/i.test(name);
  const parts = clean.split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  const filtered = parts.filter((p) => !/^(Dr\.|Lord|Lady)$/i.test(p));
  const target = filtered.length >= 2 ? filtered : parts;
  const code =
    target.length >= 2
      ? `${target[0][0]}${target[target.length - 1][0]}`
      : target[0].slice(0, 2);
  return deceased ? `${code.toUpperCase()}†` : code.toUpperCase();
}

export default function ManorBlueprint({
  locations = [],
  selectedRoomId,
  scanningRoomId,
  gameTime = "22:30",
  onSelectRoom,
  onInspectRoom,
}) {
  if (!locations.length) return null;
  const cellarUnlocked = locations.some(
    (loc) => loc.id === "wine_cellar" && !loc.is_locked
  );

  return (
    <div className="manor-blueprint-card">
      <div className="blueprint-caption-row">
        <span className="blueprint-caption">
          <Compass size={12} aria-hidden="true" /> TACTICAL MANOR RADAR ·{" "}
          {gameTime}
        </span>
        <span className="blueprint-hint">
          Click wing to focus · Double-click to sweep
        </span>
      </div>

      <svg
        viewBox="0 0 288 188"
        width="100%"
        style={{
          display: "block",
          width: "100%",
          height: "auto",
          aspectRatio: "288 / 188",
        }}
        className="blueprint-svg"
        role="group"
        aria-label="Vance Manor Architectural Floorplan"
      >
        <defs>
          <pattern
            id="bp-grid"
            width="12"
            height="12"
            patternUnits="userSpaceOnUse"
          >
            <path
              d="M 12 0 L 0 0 0 12"
              fill="none"
              stroke="var(--bp-grid-stroke)"
              strokeWidth="0.65"
            />
          </pattern>
          <linearGradient id="sweep-beam" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="transparent" />
            <stop offset="50%" stopColor="var(--bp-sweep-color)" />
            <stop offset="100%" stopColor="transparent" />
          </linearGradient>
        </defs>

        <rect x="2" y="2" width="284" height="184" rx="3" fill="url(#bp-grid)" />

        {/* Central Manor Corridor Crossways */}
        <line
          x1="138"
          y1="51"
          x2="150"
          y2="51"
          stroke="var(--bp-corridor)"
          strokeWidth="2"
        />
        <line
          x1="76"
          y1="88"
          x2="76"
          y2="100"
          stroke="var(--bp-corridor)"
          strokeWidth="2"
        />
        <line
          x1="138"
          y1="137"
          x2="150"
          y2="137"
          stroke={
            cellarUnlocked ? "var(--bp-corridor)" : "var(--bp-corridor-locked)"
          }
          strokeWidth="2"
          strokeDasharray={cellarUnlocked ? "none" : "2 2"}
        />
        <circle cx="144" cy="94" r="3" fill="var(--bp-corridor)" />

        {locations.map((loc) => {
          const zone = FLOORPLAN_ZONES[loc.id];
          if (!zone) return null;
          const isSelected = selectedRoomId === loc.id;
          const isScanning = scanningRoomId === loc.id;
          const isLocked = Boolean(loc.is_locked);
          const occupants = loc.occupants || [];
          const clueCount = (loc.items || []).length;

          const strokeColor = isSelected
            ? "var(--brass-bright)"
            : isLocked
            ? "var(--bp-room-stroke-locked)"
            : "var(--bp-room-stroke)";

          const fillColor = isSelected
            ? "var(--bp-room-fill-selected)"
            : isLocked
            ? "var(--bp-room-fill-locked)"
            : "var(--bp-room-fill)";

          return (
            <g
              key={loc.id}
              data-testid={`blueprint-zone-${loc.id}`}
              className={`bp-room-node ${isSelected ? "selected" : ""} ${
                isLocked ? "locked" : ""
              }`}
              onClick={() => onSelectRoom(loc.id)}
              onDoubleClick={() => onInspectRoom && onInspectRoom(loc.id)}
              style={{ cursor: "pointer" }}
            >
              <rect
                x={zone.x}
                y={zone.y}
                width={zone.w}
                height={zone.h}
                rx="2.5"
                fill={fillColor}
                stroke={strokeColor}
                strokeWidth={isSelected ? "1.75" : "1.1"}
                strokeDasharray={isLocked && !isSelected ? "4 2" : "none"}
              />

              {/* Architectural corner ticks when selected */}
              {isSelected && (
                <g stroke="var(--brass-bright)" strokeWidth="1.6" fill="none">
                  <path
                    d={`M ${zone.x - 2} ${zone.y + 7} V ${zone.y - 2} H ${
                      zone.x + 7
                    }`}
                  />
                  <path
                    d={`M ${zone.x + zone.w - 7} ${zone.y - 2} H ${
                      zone.x + zone.w + 2
                    } V ${zone.y + 7}`}
                  />
                  <path
                    d={`M ${zone.x - 2} ${zone.y + zone.h - 7} V ${
                      zone.y + zone.h + 2
                    } H ${zone.x + 7}`}
                  />
                  <path
                    d={`M ${zone.x + zone.w - 7} ${zone.y + zone.h + 2} H ${
                      zone.x + zone.w + 2
                    } V ${zone.y + zone.h - 7}`}
                  />
                </g>
              )}

              {/* Forensic Sweep Animation */}
              {isScanning && (
                <rect
                  x={zone.x + 1}
                  y={zone.y + 1}
                  width={zone.w - 2}
                  height={22}
                  fill="url(#sweep-beam)"
                  className="bp-sweep-bar"
                />
              )}

              {/* Decorative SVG Text (aria-hidden to avoid duplicate text matches) */}
              <g aria-hidden="true">
                <text
                  x={zone.x + 8}
                  y={zone.y + 15}
                  fontSize="7.5"
                  fontFamily="var(--font-mono)"
                  fill="var(--ink-muted)"
                  letterSpacing="0.08em"
                >
                  {zone.code}
                </text>

                {/* Status Dot */}
                <circle
                  cx={zone.x + zone.w - 10}
                  cy={zone.y + 12}
                  r="3.4"
                  fill={isLocked ? "var(--oxblood)" : "var(--verdigris)"}
                  className={isLocked ? "bp-pulse-dot" : ""}
                />

                <text
                  x={zone.x + 8}
                  y={zone.y + 32}
                  fontSize="11.5"
                  fontWeight="700"
                  fontFamily="var(--font-hud)"
                  fill="var(--ink-primary)"
                >
                  {loc.name}
                </text>

                <text
                  x={zone.x + 8}
                  y={zone.y + 44}
                  fontSize="8"
                  fill="var(--ink-secondary)"
                >
                  {isLocked
                    ? "Sealed Vault"
                    : clueCount > 0
                    ? `${clueCount} item${clueCount > 1 ? "s" : ""} visible`
                    : zone.subtitle}
                </text>

                {/* Occupant Monogram Pins */}
                {occupants.slice(0, 3).map((occ, idx) => {
                  const deceased = /\(Deceased\)/i.test(occ);
                  const pinX = zone.x + 15 + idx * 26;
                  const pinY = zone.y + 60;
                  return (
                    <g key={occ} transform={`translate(${pinX}, ${pinY})`}>
                      <rect
                        x="-10"
                        y="-7"
                        width="22"
                        height="13"
                        rx="2"
                        fill={
                          deceased
                            ? "var(--bp-pin-dead-fill)"
                            : "var(--bp-pin-fill)"
                        }
                        stroke={deceased ? "var(--oxblood)" : "var(--brass)"}
                        strokeWidth="0.9"
                      />
                      <text
                        x="1"
                        y="2.2"
                        fontSize="7"
                        fontWeight="700"
                        fontFamily="var(--font-mono)"
                        fill={
                          deceased
                            ? "var(--oxblood-bright)"
                            : "var(--brass-bright)"
                        }
                        textAnchor="middle"
                      >
                        {initialsForOccupant(occ)}
                      </text>
                    </g>
                  );
                })}
              </g>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
