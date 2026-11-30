"use client";

import { AGENT_STATUS, useAgent, type AgentState } from "@/lib/agent";

/**
 * Reachy — a fluffy cream blob creature, drawn with pure SVG/CSS
 * (no downloaded images, works offline). Inspired by the Muse profile
 * screenshot the user sent: round avatar, name underneath, live status
 * line underneath the name. See DESIGN.md for the references.
 *
 * Visual cues per state:
 *  sleeping  — in a little bed, eyes closed, floating "Zzz", slow breathing
 *  waking    — sitting up, sleepy eyes, one arm rubbing an eye
 *  searching — magnifier sweeping, a tiny search bar typing
 *  writing   — pencil bobbing over paper / keyboard keys
 *  checking  — checklist with a tick appearing
 *  delivering— big smile, happy bounce, sparkles bursting
 *  awake     — blinking, gentle bob, looking around
 *  error     — worried brows, droopy mouth, slow sway
 */
export default function AgentCompanion() {
  const { state, poke } = useAgent();
  const sleeping = state === "sleeping";
  const eyesClosed = sleeping || state === "waking";
  const worried = state === "error";
  const happy = state === "delivering";

  return (
    <button
      type="button"
      className={`agent agent-${state}`}
      onClick={poke}
      aria-label={`Reachy the agent is ${AGENT_STATUS[state]}. Click to wake Reachy.`}
      title="Click to wake Reachy"
    >
      <span className="agent-stage" aria-hidden="true">
        {sleeping && (
          <>
            <span className="agent-zzz">Z</span>
            <span className="agent-zzz z2">z</span>
            <span className="agent-zzz z3">z</span>
          </>
        )}
        {happy && (
          <>
            <span className="agent-spark s1">✦</span>
            <span className="agent-spark s2">✦</span>
            <span className="agent-spark s3">✦</span>
            <span className="agent-spark s4">✦</span>
          </>
        )}
        <svg viewBox="0 0 120 120" className="agent-svg">
          {/* fluffy fur bumps */}
          <g fill="#f3e7cf">
            <circle cx="26" cy="52" r="10" />
            <circle cx="94" cy="52" r="10" />
            <circle cx="34" cy="30" r="9" />
            <circle cx="86" cy="30" r="9" />
            <circle cx="60" cy="20" r="10" />
          </g>
          {/* body */}
          <ellipse cx="60" cy="68" rx="42" ry="40" fill="#f7ead2" />
          <ellipse cx="60" cy="74" rx="34" ry="30" fill="#fdf3df" />
          {/* arms */}
          <ellipse
            className="agent-arm left"
            cx="22"
            cy="86"
            rx="7"
            ry="11"
            fill="#f3e7cf"
            transform="rotate(18 22 86)"
          />
          <ellipse
            className="agent-arm right"
            cx="98"
            cy="86"
            rx="7"
            ry="11"
            fill="#f3e7cf"
            transform="rotate(-18 98 86)"
          />
          {/* worried brows */}
          {worried && (
            <g stroke="#8a7a5c" strokeWidth="3" strokeLinecap="round">
              <line x1="40" y1="50" x2="52" y2="55" />
              <line x1="80" y1="50" x2="68" y2="55" />
            </g>
          )}
          {/* eyes */}
          {eyesClosed ? (
            <g stroke="#3d3325" strokeWidth="3" strokeLinecap="round" fill="none">
              <path d="M40 62 q6 5 12 0" />
              <path d="M68 62 q6 5 12 0" />
            </g>
          ) : (
            <g fill="#2b2418">
              <ellipse className="agent-eye" cx="46" cy="60" rx="5" ry={happy ? 3 : 6} />
              <ellipse className="agent-eye" cx="74" cy="60" rx="5" ry={happy ? 3 : 6} />
              <circle cx="48" cy="58" r="1.8" fill="#fff" />
              <circle cx="76" cy="58" r="1.8" fill="#fff" />
            </g>
          )}
          {/* blush */}
          <ellipse cx="34" cy="72" rx="7" ry="4" fill="#f4b8a0" opacity="0.8" />
          <ellipse cx="86" cy="72" rx="7" ry="4" fill="#f4b8a0" opacity="0.8" />
          {/* mouth */}
          {worried ? (
            <path d="M52 82 q8 -6 16 0" stroke="#3d3325" strokeWidth="3" fill="none" strokeLinecap="round" />
          ) : happy ? (
            <path d="M48 78 q12 12 24 0 q-12 4 -24 0" fill="#3d3325" />
          ) : (
            <path d="M52 80 q8 6 16 0" stroke="#3d3325" strokeWidth="3" fill="none" strokeLinecap="round" />
          )}
        </svg>

        {/* state props: bed / magnifier / pencil / checklist */}
        {sleeping && (
          <span className="agent-bed">
            <span className="agent-pillow" />
            <span className="agent-blanket" />
          </span>
        )}
        {state === "searching" && (
          <span className="agent-prop agent-magnifier" aria-hidden="true">⌕</span>
        )}
        {state === "writing" && (
          <span className="agent-prop agent-pencil" aria-hidden="true">✎</span>
        )}
        {state === "checking" && (
          <span className="agent-prop agent-check" aria-hidden="true">✓</span>
        )}
        {state === "searching" && (
          <span className="agent-searchbar" aria-hidden="true">
            <span className="agent-typing">Tavily…</span>
          </span>
        )}
      </span>
      <span className="agent-name">Reachy</span>
      <span className={`agent-status agent-status-${state}`}>
        <span className={`agent-dot agent-dot-${state}`} aria-hidden="true" />
        {AGENT_STATUS[state]}
      </span>
      <span className="agent-hint">{sleeping ? "click me to wake up" : "click me to keep me awake"}</span>
    </button>
  );
}

export type { AgentState };
