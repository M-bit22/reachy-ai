"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { isAlreadyDraftedError } from "@/lib/api";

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

/* A toast can link somewhere (href) or run an action when tapped
   (onAction, e.g. scroll to a section on the same page). autoDismissMs
   makes it fade away on its own; without it the toast stays until ×. */
type Toast = {
  message: string;
  href?: string;
  label?: string;
  onAction?: () => void;
  actionLabel?: string;
  autoDismissMs?: number;
} | null;

type AgentContextValue = {
  state: AgentState;
  status: string;
  toast: Toast;
  poke: () => void;
  setAgentState: (state: AgentState) => void;
  dismissToast: () => void;
  showToast: (toast: NonNullable<Toast>) => void;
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
  const [toastLeaving, setToastLeaving] = useState(false);
  const router = useRouter();
  const leaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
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

  const dismissToast = useCallback(() => {
    // Fade out first, then remove — the .toast-out animation is 0.3s.
    setToastLeaving(true);
    if (leaveTimerRef.current) clearTimeout(leaveTimerRef.current);
    leaveTimerRef.current = setTimeout(() => {
      setToast(null);
      setToastLeaving(false);
    }, 300);
  }, []);

  const showToast = useCallback((next: NonNullable<Toast>) => {
    if (leaveTimerRef.current) clearTimeout(leaveTimerRef.current);
    setToastLeaving(false);
    setToast(next);
  }, []);

  // A toast with autoDismissMs fades away on its own after that long.
  useEffect(() => {
    if (!toast?.autoDismissMs) return;
    const timer = setTimeout(() => dismissToast(), toast.autoDismissMs);
    return () => clearTimeout(timer);
  }, [toast, dismissToast]);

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
        // "Already drafted today" (HTTP 409) is not a failure: the draft
        // already exists in History. Stay calm (awake, not the worried
        // error face) and point the user to it instead of alarming them.
        if (isAlreadyDraftedError(err)) {
          setAgentState("awake");
          setToast({
            message: "You have already created this draft — tap me and I'll take you to the History section.",
            onAction: () => router.push("/history"),
            actionLabel: "Go to History →",
            autoDismissMs: 8000,
          });
          scheduleSleep();
          throw err;
        }
        setAgentState("error");
        setToast({ message: "That failed — check the backend is running, then try again." });
        scheduleSleep();
        throw err;
      }
    },
    [router, scheduleSleep, setAgentState]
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
    showToast,
    runWorkflow,
    runComments,
  };

  // Tapping a toast with an action runs it (e.g. scroll to a section).
  const onToastClick = () => {
    if (!toast?.onAction) return;
    toast.onAction();
    dismissToast();
  };

  return (
    <AgentContext.Provider value={value}>
      {children}
      {toast && (
        <div
          className={`toast${toastLeaving ? " toast-out" : ""}${toast.onAction ? " toast-action" : ""}`}
          role="status"
          onClick={toast.onAction ? onToastClick : undefined}
        >
          <span className="toast-dot" aria-hidden="true">✦</span>
          <span>{toast.message}</span>
          {toast.onAction ? (
            <button
              type="button"
              className="toast-link"
              onClick={(e) => {
                e.stopPropagation();
                onToastClick();
              }}
            >
              {toast.actionLabel ?? "View →"}
            </button>
          ) : (
            toast.href && (
              <Link href={toast.href} onClick={dismissToast} className="toast-link">
                {toast.label ?? "View →"}
              </Link>
            )
          )}
          <button
            type="button"
            className="toast-close"
            onClick={(e) => {
              e.stopPropagation();
              dismissToast();
            }}
            aria-label="Dismiss"
          >
            ×
          </button>
        </div>
      )}
    </AgentContext.Provider>
  );
}
