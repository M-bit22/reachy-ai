"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { getApiKeys, getStoredToken, saveApiKeys } from "@/lib/api";

/** First-visit welcome popup: "Hi! Reachy needs fuel".
 *
 * Reachy runs on two free keys — Tavily (fresh trends and jobs) and
 * Gemini (the writing). Until now everyone quietly shared the
 * owner's keys; this popup greets a new user once, hands them the
 * two links, and lets them paste both keys right here, so Reachy
 * runs on their fuel from day one.
 *
 * It only ever shows to a logged-in user who has NOT set either key
 * and has NOT dismissed it before (localStorage
 * "careerreach-keys-prompt-seen"). It never appears on /auth, /demo
 * or /setup, and it never blocks the page behind it — the overlay
 * and the × both dismiss it, and the quiet link underneath means
 * "use the shared keys for now". The Dashboard's first-visit tour
 * card is untouched and works as before. */
const SEEN_KEY = "careerreach-keys-prompt-seen";
const HIDDEN_PATHS = ["/auth", "/demo", "/setup"];

export default function KeysWelcomeModal() {
  const pathname = usePathname();
  const [visible, setVisible] = useState(false);
  const [tavilyInput, setTavilyInput] = useState("");
  const [geminiInput, setGeminiInput] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    // Not logged in, already seen, or on a page that must stay
    // clean (login, tour, setup) — never show.
    if (!getStoredToken()) return;
    if (HIDDEN_PATHS.includes(pathname)) return;
    if (window.localStorage.getItem(SEEN_KEY)) return;
    let cancelled = false;
    getApiKeys()
      .then((status) => {
        if (cancelled) return;
        if (status.tavily_set && status.gemini_set) {
          // Already fuelled — remember that and never ask again.
          window.localStorage.setItem(SEEN_KEY, "1");
          return;
        }
        setVisible(true);
      })
      .catch(() => {
        // Backend down or 401: stay quiet, never nag when offline.
      });
    return () => {
      cancelled = true;
    };
  }, [pathname]);

  function dismiss() {
    window.localStorage.setItem(SEEN_KEY, "1");
    setVisible(false);
  }

  async function onSave() {
    const patch: { tavily_api_key?: string; gemini_api_key?: string } = {};
    if (tavilyInput.trim()) patch.tavily_api_key = tavilyInput.trim();
    if (geminiInput.trim()) patch.gemini_api_key = geminiInput.trim();
    if (Object.keys(patch).length === 0) {
      setError("Paste at least one key first — either one helps Reachy.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      await saveApiKeys(patch);
      // Saved: Reachy is fuelled, so the popup has done its job.
      dismiss();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your keys.");
    } finally {
      setSaving(false);
    }
  }

  if (!visible) return null;

  return (
    <div className="modal-overlay" onClick={dismiss} role="dialog" aria-label="Reachy needs fuel">
      <div className="modal-card anim-card" onClick={(e) => e.stopPropagation()}>
        <button type="button" className="modal-close" onClick={dismiss} aria-label="Close">
          ×
        </button>
        <h2>Hi! Reachy needs fuel</h2>
        <p className="muted">
          Reachy is awake and ready — but he runs on two little keys.
          <strong> Tavily</strong> finds the fresh trends and jobs.
          <strong> Gemini</strong> writes the drafts. Both are free, both take
          about a minute to grab, and your keys stay in your account only.
        </p>
        <p className="muted">Three tiny steps, then Reachy does the rest:</p>
        <ol className="muted">
          <li>Grab your free keys below.</li>
          <li>Paste them here.</li>
          <li>That&apos;s it — go click Generate.</li>
        </ol>
        <div className="row">
          <a className="link-btn" href="https://tavily.com" target="_blank" rel="noreferrer">
            Get a free Tavily key →
          </a>
          <a className="link-btn" href="https://aistudio.google.com" target="_blank" rel="noreferrer">
            Get a free Gemini key →
          </a>
        </div>
        {error && <div className="error">{error}</div>}
        <label htmlFor="keys-modal-tavily">Tavily API key</label>
        <input
          id="keys-modal-tavily"
          type="password"
          autoComplete="off"
          value={tavilyInput}
          onChange={(e) => setTavilyInput(e.target.value)}
          placeholder="Paste your Tavily key here (starts with tvly-…)"
        />
        <label htmlFor="keys-modal-gemini">Gemini API key</label>
        <input
          id="keys-modal-gemini"
          type="password"
          autoComplete="off"
          value={geminiInput}
          onChange={(e) => setGeminiInput(e.target.value)}
          placeholder="Paste your Gemini key here"
        />
        <div className="row">
          <button type="button" className="primary" onClick={onSave} disabled={saving}>
            {saving ? "Saving…" : "Save my keys & wake Reachy"}
          </button>
        </div>
        <p className="small">
          <button type="button" className="toast-link" onClick={dismiss}>
            I&apos;ll use the shared keys for now
          </button>
        </p>
      </div>
    </div>
  );
}
