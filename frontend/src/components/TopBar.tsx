"use client";

import { useSyncExternalStore } from "react";
import { getDemo, setDemo } from "@/lib/api";

function subscribe(callback: () => void): () => void {
  window.addEventListener("reach-demo-change", callback);
  return () => window.removeEventListener("reach-demo-change", callback);
}

export default function TopBar({ title }: { title: string }) {
  // Demo mode lives in localStorage (an external store), so
  // useSyncExternalStore is the correct React pattern for it.
  const demo = useSyncExternalStore(subscribe, getDemo, () => true);

  return (
    <header className="topbar">
      <h1>{title}</h1>
      <div className="spacer" />
      <span className={`badge ${demo ? "sample" : "live"}`}>
        {demo ? "DEMO — SAMPLE data" : "LIVE — Tavily + Gemini"}
      </span>
      <label className="toggle">
        Demo mode
        <button
          type="button"
          onClick={() => setDemo(!demo)}
          aria-pressed={demo}
        >
          {demo ? "On" : "Off"}
        </button>
      </label>
    </header>
  );
}
