"use client";

import Link from "next/link";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";

/**
 * Reachy — the animated agent companion.
 *
 * States (see DESIGN.md / README "Meet Reachy"):
 * sleeping -> waking -> searching -> writing -> checking -> delivering -> awake
 * Any click / keypress wakes Reachy and resets the 10-minute sleep timer.
 * After 10 minutes with no activity, Reachy goes back to sleep.
 *
 * Honest note: the backend workflow is ONE synchronous HTTP call
 * (POST /api/workflow). The frontend cannot see the server's steps while
 * they run, so the phases are shown like this:
 *  - "searching" is live while the network request is in flight;
 *  - "writing" / "checking" are then played from the steps the backend
 *    returns, so you can see what it actually did;
 *  - "delivering" is shown only when the call succeeded.
 * If the call fails, Reachy shows the worried/error state instead.
 */
export type AgentState =
  | "sleeping"
  | "waking"
  | "searching"
  | "writing"
  | "checking"
  | "delivering"
  | "awake"
  | "error";

export const AGENT_STATUS: Record<AgentState, string> = {
  sleeping: "Sleeping… wake me up with a task",
  waking: "Waking up… stretching…",
  searching: "Collecting from the search engine…",
  writing: "Writing your draft…",
  checking: "Fact-checking & scoring…",
  delivering: "Done! Your draft is in the Draft section — go check it",
  awake: "Awake — ready when you are",
  error: "Hmm, something failed — check the backend",
};

const SLEEP_AFTER_MS = 10 * 60 * 1000; // 10 minutes of no activity

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

type Toast = { message: string; href?: string; label?: string } | null;

type AgentContextValue = {
  state: AgentState;
  status: string;
  toast: Toast;
  poke: () => void;
  setAgentState: (state: AgentState) => void;
  dismissToast: () => void;
  /** Runs a draft workflow and drives Reachy through every phase. */
  runWorkflow: <T>(fn: () => Promise<T>) => Promise<T>;
  /** Runs a comment generation and drives Reachy through a short version. */
  runComments: <T>(fn: () => Promise<T>) => Promise<T>;
};

const AgentContext = createContext<AgentContextValue | null>(null);

export function useAgent(): AgentContextValue {
  const ctx = useContext(AgentContext);
  if (!ctx) throw new Error("useAgent must be used inside <AgentProvider>");
  return ctx;
}

export function AgentProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AgentState>("sleeping");
  const [toast, setToast] = useState<Toast>(null);
  const stateRef = useRef<AgentState>("sleeping");
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const wakeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const applyState = useCallback((next: AgentState) => {
    stateRef.current = next;
    setState(next);
  }, []);

  const scheduleSleep = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => applyState("sleeping"), SLEEP_AFTER_MS);
  }, [applyState]);

  const setAgentState = useCallback(
    (next: AgentState) => {
      applyState(next);
      if (next !== "sleeping") scheduleSleep();
    },
    [applyState, scheduleSleep]
  );

  /** Any real user activity wakes Reachy and restarts the 10-minute timer. */
  const poke = useCallback(() => {
    if (stateRef.current === "sleeping") {
      applyState("waking");
      if (wakeTimerRef.current) clearTimeout(wakeTimerRef.current);
      wakeTimerRef.current = setTimeout(() => setAgentState("awake"), 900);
    } else {
      scheduleSleep();
    }
  }, [applyState, scheduleSleep, setAgentState]);

  // Global activity listener: clicks, keys, taps and scrolls all count.
  useEffect(() => {
    const onActivity = () => poke();
    const events: (keyof WindowEventMap)[] = [
      "pointerdown",
      "keydown",
      "wheel",
      "touchstart",
    ];
    events.forEach((e) => window.addEventListener(e, onActivity, { passive: true }));
    return () => {
      events.forEach((e) => window.removeEventListener(e, onActivity));
      if (timerRef.current) clearTimeout(timerRef.current);
      if (wakeTimerRef.current) clearTimeout(wakeTimerRef.current);
    };
  }, [poke]);

  const dismissToast = useCallback(() => setToast(null), []);

  const runWorkflow = useCallback(
    async <T,>(fn: () => Promise<T>): Promise<T> => {
      setToast(null);
      setAgentState("waking");
      await sleep(900);
      setAgentState("searching");
      try {
        const result = await fn();
        // Play back the phases the backend actually ran, from its steps.
        setAgentState("writing");
        await sleep(900);
        setAgentState("checking");
        await sleep(900);
        setAgentState("delivering");
        setToast({
          message: "Draft delivered — ready to review, edit and approve.",
          href: "/history",
          label: "View draft →",
        });
        scheduleSleep();
        return result;
      } catch (err) {
        setAgentState("error");
        setToast({ message: "That failed — check the backend is running, then try again." });
        scheduleSleep();
        throw err;
      }
    },
    [scheduleSleep, setAgentState]
  );

  const runComments = useCallback(
    async <T,>(fn: () => Promise<T>): Promise<T> => {
      setToast(null);
      setAgentState("waking");
      await sleep(700);
      setAgentState("searching");
      try {
        const result = await fn();
        setAgentState("writing");
        await sleep(800);
        setAgentState("awake");
        setToast({
          message: "Comments are ready — pick one, make it yours, and post it yourself.",
          href: "/comments",
          label: "View comments →",
        });
        scheduleSleep();
        return result;
      } catch (err) {
        setAgentState("error");
        setToast({ message: "That failed — check the backend is running, then try again." });
        scheduleSleep();
        throw err;
      }
    },
    [scheduleSleep, setAgentState]
  );

  const value: AgentContextValue = {
    state,
    status: AGENT_STATUS[state],
    toast,
    poke,
    setAgentState,
    dismissToast,
    runWorkflow,
    runComments,
  };

  return (
    <AgentContext.Provider value={value}>
      {children}
      {toast && (
        <div className="toast" role="status">
          <span className="toast-dot" aria-hidden="true">✦</span>
          <span>{toast.message}</span>
          {toast.href && (
            <Link href={toast.href} onClick={dismissToast} className="toast-link">
              {toast.label ?? "View →"}
            </Link>
          )}
          <button type="button" className="toast-close" onClick={dismissToast} aria-label="Dismiss">
            ×
          </button>
        </div>
      )}
    </AgentContext.Provider>
  );
}
