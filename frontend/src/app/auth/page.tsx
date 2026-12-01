"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import TopBar from "@/components/TopBar";
import { login, register } from "@/lib/api";

/** Log in / Sign up. One account per person: your drafts, jobs,
 *  cover letters, resumes and profile belong to you only, and no
 *  other user can see them. New signups go to the setup page first
 *  (tell CareerReach who you are), returning logins go straight to
 *  the Dashboard. */
export default function AuthPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "signup">("signup");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit() {
    setError("");
    if (!email.includes("@")) {
      setError("Enter a valid email address.");
      return;
    }
    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }
    if (mode === "signup" && !name.trim()) {
      setError("Tell us your name.");
      return;
    }
    setBusy(true);
    try {
      if (mode === "signup") {
        await register(email.trim(), password, name.trim());
        router.push("/setup");
      } else {
        await login(email.trim(), password);
        router.push("/");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <TopBar title="CareerReach AI" />
      <main className="content space">
        <div className="card space anim-card" style={{ maxWidth: 480 }}>
          <h2>{mode === "signup" ? "Create your account" : "Welcome back"}</h2>
          <p className="muted">
            {mode === "signup"
              ? "One account per person — your drafts, jobs, cover letters and profile stay yours only."
              : "Log in to see your own drafts, jobs and cover letters."}
          </p>
          {error && <div className="error">{error}</div>}
          {mode === "signup" && (
            <label>
              Your name
              <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Muhammad Ali Waqas" />
            </label>
          )}
          <label>
            Email
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
            />
          </label>
          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 6 characters"
            />
          </label>
          <div className="row">
            <button className="primary" type="button" onClick={submit} disabled={busy}>
              {busy ? "Please wait…" : mode === "signup" ? "Sign up" : "Log in"}
            </button>
            <button
              type="button"
              onClick={() => {
                setError("");
                setMode(mode === "signup" ? "login" : "signup");
              }}
            >
              {mode === "signup" ? "I already have an account →" : "Create a new account →"}
            </button>
          </div>
          <p className="muted small">
            New here? <Link href="/demo">See how CareerReach AI works →</Link> first — no account needed for the tour.
          </p>
        </div>
      </main>
    </>
  );
}
