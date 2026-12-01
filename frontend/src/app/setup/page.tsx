"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import TopBar from "@/components/TopBar";
import { getProfile, getProjects, saveProfile } from "@/lib/api";
import type { Profile, ProjectInput } from "@/lib/types";

function emptyProfile(): Profile {
  return {
    name: "",
    headline: "",
    location: "",
    email: "",
    linkedin: "",
    github: "",
    skills: [],
    projects: [],
  };
}

export default function SetupPage() {
  const [form, setForm] = useState<Profile>(emptyProfile);
  const [skillsText, setSkillsText] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [saving, setSaving] = useState(false);
  const [importing, setImporting] = useState(false);

  useEffect(() => {
    // Prefill from the saved profile, so this page is also where you
    // edit your details later — not only a first-run form.
    getProfile()
      .then((profile) => {
        setForm(profile);
        setSkillsText(profile.skills.join(", "));
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Backend not reachable.");
      })
      .finally(() => setLoading(false));
  }, []);

  function setField<K extends keyof Profile>(key: K, value: Profile[K]) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  function setProject(index: number, key: keyof ProjectInput, value: string) {
    setForm((prev) => ({
      ...prev,
      projects: prev.projects.map((p, i) => (i === index ? { ...p, [key]: value } : p)),
    }));
  }

  function addProject() {
    setForm((prev) => ({
      ...prev,
      projects: [...prev.projects, { name: "", description: "", url: "" }],
    }));
  }

  function removeProject(index: number) {
    setForm((prev) => ({
      ...prev,
      projects: prev.projects.filter((_, i) => i !== index),
    }));
  }

  async function importFromGithub() {
    const username = form.github.trim();
    if (!username) {
      setError("Type your GitHub username first, then import.");
      return;
    }
    setImporting(true);
    setError("");
    setDone("");
    try {
      const result = await getProjects(username);
      if (!result.github_live) {
        setError(
          `Could not read public repos for "${username}" — check the username, or type your projects in by hand.`
        );
        return;
      }
      const existing = new Set(form.projects.map((p) => p.name.toLowerCase()));
      const imported: ProjectInput[] = result.github_repos
        .filter((repo) => repo.name && !existing.has(repo.name.toLowerCase()))
        .map((repo) => ({ name: repo.name, description: repo.description || "", url: repo.url || "" }));
      if (imported.length === 0) {
        setDone("No new repos to add — they are already in your list.");
        return;
      }
      setForm((prev) => ({ ...prev, projects: [...prev.projects, ...imported] }));
      setDone(`Imported ${imported.length} project${imported.length === 1 ? "" : "s"} from GitHub.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "GitHub import failed.");
    } finally {
      setImporting(false);
    }
  }

  async function onSave() {
    if (!form.name.trim()) {
      setError("Your name is required.");
      return;
    }
    setSaving(true);
    setError("");
    setDone("");
    try {
      const skills = skillsText.split(",").map((s) => s.trim()).filter(Boolean);
      const saved = await saveProfile({ ...form, skills });
      setForm(saved);
      setSkillsText(saved.skills.join(", "));
      setDone("Your details are saved. CareerReach AI will now write drafts and cover letters that sound like you.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your profile.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <TopBar title="Set up CareerReach AI" />
      <main className="content space">
        <p className="muted">
          CareerReach AI works for whoever is using it — tell it who you are once,
          and your drafts, cover letters and job matches will use your real
          projects and skills, not someone else&apos;s. You can change any of this
          later from this same page.
        </p>
        {error && <div className="error">{error}</div>}
        {done && <div className="success">{done}</div>}
        {loading && <div className="grid two">{[0, 1].map((i) => (<div key={i} className="skeleton" />))}</div>}
        {!loading && (
          <div className="card space anim-card">
            <h2>About you</h2>
            <label htmlFor="setup-name">Name *</label>
            <input
              id="setup-name"
              type="text"
              value={form.name}
              onChange={(e) => setField("name", e.target.value)}
              placeholder="e.g. Muhammad Ali Waqas"
            />
            <label htmlFor="setup-headline">Headline</label>
            <input
              id="setup-headline"
              type="text"
              value={form.headline}
              onChange={(e) => setField("headline", e.target.value)}
              placeholder="e.g. AI Engineer, Lahore"
            />
            <label htmlFor="setup-location">Location</label>
            <input
              id="setup-location"
              type="text"
              value={form.location}
              onChange={(e) => setField("location", e.target.value)}
              placeholder="e.g. Lahore, Pakistan"
            />
            <label htmlFor="setup-email">Email</label>
            <input
              id="setup-email"
              type="email"
              value={form.email}
              onChange={(e) => setField("email", e.target.value)}
              placeholder="e.g. you@example.com"
            />
            <label htmlFor="setup-linkedin">LinkedIn URL</label>
            <input
              id="setup-linkedin"
              type="text"
              value={form.linkedin}
              onChange={(e) => setField("linkedin", e.target.value)}
              placeholder="e.g. https://www.linkedin.com/in/your-name/"
            />
            <label htmlFor="setup-github">GitHub username (optional)</label>
            <input
              id="setup-github"
              type="text"
              value={form.github}
              onChange={(e) => setField("github", e.target.value)}
              placeholder="e.g. M-bit22"
            />
            <label htmlFor="setup-skills">Skills (comma-separated)</label>
            <input
              id="setup-skills"
              type="text"
              value={skillsText}
              onChange={(e) => setSkillsText(e.target.value)}
              placeholder="e.g. Python, RAG, LangChain, Flask"
            />

            <h2>Your projects</h2>
            <p className="muted small">
              Drafts and cover letters only mention these real projects — never invented ones.
              Add as many as you like, or import them from GitHub.
            </p>
            <div className="row">
              <button type="button" onClick={importFromGithub} disabled={importing}>
                {importing ? "Importing…" : "Import my projects from GitHub"}
              </button>
            </div>
            {form.projects.map((project, i) => (
              <div key={i} className="card space">
                <label htmlFor={`setup-project-name-${i}`}>Project name</label>
                <input
                  id={`setup-project-name-${i}`}
                  type="text"
                  value={project.name}
                  onChange={(e) => setProject(i, "name", e.target.value)}
                  placeholder="e.g. CryptoInsight"
                />
                <label htmlFor={`setup-project-desc-${i}`}>One-line description</label>
                <input
                  id={`setup-project-desc-${i}`}
                  type="text"
                  value={project.description}
                  onChange={(e) => setProject(i, "description", e.target.value)}
                  placeholder="e.g. RAG chatbot over 800+ news articles"
                />
                <label htmlFor={`setup-project-url-${i}`}>Link (optional)</label>
                <input
                  id={`setup-project-url-${i}`}
                  type="text"
                  value={project.url}
                  onChange={(e) => setProject(i, "url", e.target.value)}
                  placeholder="e.g. https://github.com/you/project"
                />
                <div className="row">
                  <button type="button" onClick={() => removeProject(i)}>
                    Remove this project
                  </button>
                </div>
              </div>
            ))}
            <div className="row">
              <button type="button" onClick={addProject}>
                Add project
              </button>
            </div>

            <div className="row">
              <button type="button" className="primary" onClick={onSave} disabled={saving}>
                {saving ? "Saving…" : "Save my details"}
              </button>
              {done && (
                <>
                  <Link href="/demo">See how it works →</Link>
                  <Link href="/">Go to Dashboard →</Link>
                </>
              )}
            </div>
          </div>
        )}
      </main>
    </>
  );
}
