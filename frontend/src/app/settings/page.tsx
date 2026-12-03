"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import TopBar from "@/components/TopBar";
import { clearApiKeys, getApiKeys, getProfile, saveApiKeys } from "@/lib/api";
import type { ApiKeyStatus, Profile } from "@/lib/types";

/** Your API keys — Reachy's fuel. Reachy runs on two free keys:
 *  Tavily finds the fresh trends and jobs, Gemini writes the drafts.
 *  Your keys are used first; without them Reachy falls back to the
 *  shared server keys (and gets tired when everyone shares).
 *
 *  The saved key values are NEVER shown back in these inputs — only
 *  whether each key is set. The form only sends the fields you
 *  actually typed in, so saving never wipes a key by accident. */
function ApiKeysCard() {
  const [status, setStatus] = useState<ApiKeyStatus | null>(null);
  const [tavilyInput, setTavilyInput] = useState("");
  const [geminiInput, setGeminiInput] = useState("");
  const [modelInput, setModelInput] = useState("");
  const [saving, setSaving] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  useEffect(() => {
    getApiKeys()
      .then(setStatus)
      .catch(() => {
        // Offline / backend down: the rest of Settings still works.
      });
  }, []);

  async function onSave() {
    // Only send the fields the user typed in — untouched fields are
    // omitted, so an empty box never clears a saved key by mistake.
    const patch: { tavily_api_key?: string; gemini_api_key?: string; gemini_model?: string } = {};
    if (tavilyInput.trim()) patch.tavily_api_key = tavilyInput.trim();
    if (geminiInput.trim()) patch.gemini_api_key = geminiInput.trim();
    if (modelInput.trim()) patch.gemini_model = modelInput.trim();
    if (Object.keys(patch).length === 0) {
      setError("Nothing to save — paste a key first, or change the model.");
      setDone("");
      return;
    }
    setSaving(true);
    setError("");
    setDone("");
    try {
      const saved = await saveApiKeys(patch);
      setStatus(saved);
      setTavilyInput("");
      setGeminiInput("");
      setModelInput("");
      setDone("Your keys are saved. Reachy now runs on your fuel, not the shared tank.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your keys.");
    } finally {
      setSaving(false);
    }
  }

  async function onClear() {
    if (!window.confirm("Remove your own keys? Reachy will use the shared server keys again.")) return;
    setClearing(true);
    setError("");
    setDone("");
    try {
      const saved = await clearApiKeys();
      setStatus(saved);
      setTavilyInput("");
      setGeminiInput("");
      setModelInput("");
      setDone("Your keys are removed. Reachy is back on the shared server keys.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove your keys.");
    } finally {
      setClearing(false);
    }
  }

  return (
    <div className="card space anim-card">
      <h2>Your API keys — Reachy&apos;s fuel</h2>
      <p className="muted">
        Reachy runs on two free keys: Tavily finds the fresh trends and jobs,
        Gemini writes the drafts. Bring your own and he works on your fuel —
        without them he sips from the shared tank, and that runs dry fast when
        everyone shares. Your keys stay in your account only, and they are never
        shown back to anyone — not even to you.
      </p>
      <div className="row">
        <a className="link-btn" href="https://tavily.com" target="_blank" rel="noreferrer">
          Get a free Tavily key →
        </a>
        <a className="link-btn" href="https://aistudio.google.com" target="_blank" rel="noreferrer">
          Get a free Gemini key →
        </a>
      </div>
      {status && (
        <p>
          {status.source === "own" ? (
            <>Using <strong>your own keys</strong> — Reachy is fully fuelled.</>
          ) : (
            <>Using the <strong>shared server keys</strong> — Reachy gets tired when everyone shares.</>
          )}
          {" "}{status.tavily_set ? `Tavily key set ${status.tavily_hint || ""}` : "Tavily key: not set"}
          {" · "}
          {status.gemini_set ? `Gemini key set ${status.gemini_hint || ""}` : "Gemini key: not set"}
        </p>
      )}
      {error && <div className="error">{error}</div>}
      {done && <div className="success">{done}</div>}
      <label htmlFor="settings-tavily-key">Tavily API key</label>
      <input
        id="settings-tavily-key"
        type="password"
        autoComplete="off"
        value={tavilyInput}
        onChange={(e) => setTavilyInput(e.target.value)}
        placeholder="Paste your Tavily key here (starts with tvly-…)"
      />
      <label htmlFor="settings-gemini-key">Gemini API key</label>
      <input
        id="settings-gemini-key"
        type="password"
        autoComplete="off"
        value={geminiInput}
        onChange={(e) => setGeminiInput(e.target.value)}
        placeholder="Paste your Gemini key here"
      />
      <label htmlFor="settings-gemini-model">Gemini model (optional)</label>
      <input
        id="settings-gemini-model"
        type="text"
        autoComplete="off"
        value={modelInput}
        onChange={(e) => setModelInput(e.target.value)}
        placeholder="gemini-3.8-flash"
      />
      <p className="muted small">
        Leave a box empty and it stays as it is — an empty box never deletes a
        saved key. Use Remove below if you really want your keys gone.
      </p>
      <div className="row">
        <button type="button" className="primary" onClick={onSave} disabled={saving}>
          {saving ? "Saving…" : "Save my keys"}
        </button>
        <button type="button" className="danger" onClick={onClear} disabled={clearing || saving}>
          {clearing ? "Removing…" : "Remove my keys"}
        </button>
      </div>
    </div>
  );
}

export default function SettingsPage() {
  // NEXT_PUBLIC_ vars are inlined at build time; no state/effect needed.
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  // The "who this is for" card shows the current user, not a
  // hardcoded name — every user sees their own details here.
  const [profile, setProfile] = useState<Profile | null>(null);

  useEffect(() => {
    getProfile()
      .then(setProfile)
      .catch(() => {
        // Offline / backend down: the rest of Settings still works.
      });
  }, []);

  return (
    <>
      <TopBar title="Settings" />
      <main className="content space">
        <div className="card space anim-card">
          <h2>Meet Reachy — your agent companion</h2>
          <p className="muted">
            Reachy lives in the sidebar on every page. Click Reachy any time to wake
            him up. He sleeps when you do nothing for 10 minutes, wakes up when you
            click Generate, searches the web, writes your draft, checks it, and then
            smiles and tells you the draft is ready. If something fails, he looks
            worried and asks you to check the backend.
          </p>
          <p className="muted small">
            Sleeping → Waking up → Collecting from the search engine → Writing your
            draft → Fact-checking &amp; scoring → Done! → Awake for 10 minutes → Sleeping again.
          </p>
        </div>

        <div className="card space">
          <h2>Who this is for</h2>
          {profile ? (
            <>
              <p>
                <strong>{profile.name || "Your name"}</strong>
                {profile.headline ? ` — ${profile.headline}` : ""}
                {profile.location ? `, ${profile.location}` : ""}
              </p>
              {profile.skills.length > 0 && (
                <p className="muted">Skills: {profile.skills.join(" · ")}</p>
              )}
              <p>
                {profile.linkedin && (
                  <a href={profile.linkedin} target="_blank" rel="noreferrer">LinkedIn</a>
                )}
                {profile.linkedin && profile.github && " · "}
                {profile.github && (
                  <a href={`https://github.com/${profile.github}`} target="_blank" rel="noreferrer">GitHub ({profile.github})</a>
                )}
              </p>
              <p className="muted">
                Wrong details? Fix them on the <Link href="/setup">My Profile</Link> page.
              </p>
            </>
          ) : (
            <p className="muted">Loading your profile…</p>
          )}
          <p>
            New here? <Link href="/demo">See how CareerReach AI works →</Link>
          </p>
        </div>

        <div className="card space">
          <h2>Real projects only</h2>
          <p className="muted">
            The agent only mentions these real projects. It never invents a company,
            a job, or a statistic.{" "}
            {profile && profile.projects.length > 0
              ? profile.projects.map((p) => p.name).filter(Boolean).join(" · ")
              : "No projects saved yet — add them on the My Profile page."}
          </p>
        </div>

        <ApiKeysCard />

        <div className="card space">
          <h2>Backend</h2>
          <p>API URL: <code>{apiUrl}</code></p>
          <p className="muted">
            Live mode needs API keys — yours from the card above, or the shared
            server keys when you have not added your own. Without any keys the app
            runs in demo mode with SAMPLE trends and the offline template.
          </p>
          <p className="muted">
            Demo mode is the toggle in the top bar. When it is ON, the frontend asks
            the backend for SAMPLE trends. When it is OFF, it asks for live Tavily trends.
            In v1 the checkbox stayed ticked in live mode — that bug is fixed here.
          </p>
        </div>

        <div className="card space">
          <h2>Safety</h2>
          <p className="muted">
            This app NEVER posts or comments on LinkedIn by itself. Drafts only.
            You read, edit, approve, and post each one yourself. Never use an
            unofficial LinkedIn tool that asks for your password or session cookie.
          </p>
        </div>
      </main>
    </>
  );
}
