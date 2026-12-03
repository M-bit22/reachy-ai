import type { ApiKeyStatus, ApiKeyUpdate, AuthResponse, AuthUser, CommentResult, CoverLetterResult, Draft, Job, JobCategory, JobsResult, PerformanceRecord, PerformanceResult, Profile, Resume, SavedCoverLetter, Stats, TrendCategory, TrendsResult, WorkflowResult } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const TOKEN = process.env.NEXT_PUBLIC_REACH_TOKEN || "dev-token-change-me";

/** Accounts (CareerReach AI step 2): every user signs up / logs in
 *  and gets their own data on the server. The JWT lives in
 *  localStorage; the backend accepts it as `Authorization: Bearer`.
 *  Without a JWT the old X-Reach-Token header is sent instead, so
 *  local dev and the old single-token setup keep working. */
const TOKEN_KEY = "careerreach-token";
const USER_KEY = "careerreach-user";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as AuthUser) : null;
  } catch {
    return null;
  }
}

/** Headers for one request: the user's JWT when logged in, else the
 *  legacy shared token. */
export function authHeaders(): Record<string, string> {
  const jwt = getStoredToken();
  if (jwt) return { Authorization: `Bearer ${jwt}` };
  return { "X-Reach-Token": TOKEN };
}

async function request<T>(path: string, init?: RequestInit, timeoutMs?: number, timeoutMessage?: string): Promise<T> {
  const controller = new AbortController();
  const timer = timeoutMs ? setTimeout(() => controller.abort(), timeoutMs) : null;
  try {
    const res = await fetch(`${API_URL}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...authHeaders(),
        ...(init?.headers || {}),
      },
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error((body as { detail?: string }).detail || `Request failed: ${res.status}`);
    }
    return res.json() as Promise<T>;
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new Error(timeoutMessage || "Request timed out — the backend took too long. Try again.");
    }
    throw err;
  } finally {
    if (timer) clearTimeout(timer);
  }
}

export async function getTrends(demo: boolean, category: TrendCategory = "ai", refresh = false): Promise<TrendsResult> {
  // refresh=true forces a live Tavily search ("Refresh anyway").
  // Default (false) serves the 6-hour cache — no credits burned.
  return request(`/api/trends?demo=${demo}&category=${category}&refresh=${refresh}`);
}

export async function getStats(): Promise<Stats> {
  return request("/api/stats");
}

export async function getDrafts(): Promise<{ drafts: Draft[]; count: number }> {
  return request("/api/drafts");
}

/**
 * The backend refuses a second draft for the same trend on the same day
 * (HTTP 409, detail "Already drafted today"). The draft already exists
 * in History — this is NOT a failure, so callers must not show it as one.
 * The message survives request() because it throws Error(detail).
 */
export function isAlreadyDraftedError(err: unknown): boolean {
  return err instanceof Error && err.message.toLowerCase().includes("already drafted today");
}

export async function runWorkflow(trendTitle: string | null, demo: boolean, category: TrendCategory = "ai"): Promise<WorkflowResult> {
  // 90s timeout: the backend now answers within ~45s (Gemini is
  // bounded, then the offline template answers), so 90s means the
  // backend itself is stuck — show a clear message, not a spinner.
  return request(
    "/api/workflow",
    {
      method: "POST",
      body: JSON.stringify({ trend_title: trendTitle, demo, category }),
    },
    90000,
    "Draft is taking too long — try again."
  );
}

export async function approveDraft(id: string): Promise<Draft> {
  return request(`/api/drafts/${id}/approve`, { method: "POST" });
}

export async function setDraftStatus(id: string, status: string): Promise<Draft> {
  return request(`/api/drafts/${id}/status`, {
    method: "POST",
    body: JSON.stringify({ status }),
  });
}

export async function generateComments(postText: string): Promise<CommentResult> {
  // Only the pasted post is sent now — the backend derives the topic
  // from it and detects a trailing question automatically.
  return request("/api/comments", {
    method: "POST",
    body: JSON.stringify({ post_text: postText }),
  });
}

export async function getJobs(demo: boolean, refresh = false, category: JobCategory = "ai"): Promise<JobsResult> {
  return request(`/api/jobs?demo=${demo}&refresh=${refresh}&category=${category}`);
}

export async function refreshJobs(demo: boolean, category: JobCategory = "ai", force = false): Promise<JobsResult> {
  // force=true is "Refresh anyway": it skips the 6-hour cache and
  // searches Tavily live. Default (false) returns the saved jobs
  // with cached=true when the last live refresh is still fresh.
  return request("/api/jobs/refresh", {
    method: "POST",
    body: JSON.stringify({ demo, category, force }),
  });
}

/** "2 hr ago" for an ISO timestamp — used for "Last refreshed". */
export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return "";
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "";
  const seconds = Math.max(0, Math.floor((Date.now() - then) / 1000));
  if (seconds < 60) return "just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} hr${hours === 1 ? "" : "s"} ago`;
  const days = Math.floor(hours / 24);
  return `${days} day${days === 1 ? "" : "s"} ago`;
}

export async function setJobStatus(id: string, status: string): Promise<Job> {
  return request(`/api/jobs/${id}/status`, {
    method: "POST",
    body: JSON.stringify({ status }),
  });
}

export async function generateCoverLetter(id: string, job?: Job): Promise<CoverLetterResult> {
  // Send the full job in the body: after a cloud restart the saved
  // job may be gone on the server, and the backend uses the body job
  // instead of returning a 404. 60s timeout — the backend answers
  // with the offline template within ~45s when Gemini is slow.
  return request(
    `/api/jobs/${id}/cover-letter`,
    { method: "POST", body: JSON.stringify({ job: job ?? null }) },
    60000
  );
}

export async function getCoverLetters(): Promise<{ cover_letters: SavedCoverLetter[]; count: number }> {
  return request("/api/cover-letters");
}

export async function updateCoverLetter(id: string, text: string): Promise<SavedCoverLetter> {
  return request(`/api/cover-letters/${id}`, {
    method: "PUT",
    body: JSON.stringify({ cover_letter: text }),
  });
}

export async function deleteCoverLetter(id: string): Promise<{ deleted: string }> {
  return request(`/api/cover-letters/${id}`, { method: "DELETE" });
}

export async function downloadCoverLetterPdf(id: string): Promise<void> {
  // The PDF endpoint needs the token header, so a plain link would
  // 401 — fetch it with the token, then trigger a browser download.
  const res = await fetch(`${API_URL}/api/cover-letters/${id}/pdf`, {
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`Download failed: ${res.status}`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `cover-letter-${id}.pdf`;
  link.click();
  URL.revokeObjectURL(url);
}

export async function getPerformance(): Promise<PerformanceResult> {
  return request("/api/performance");
}

export async function addPerformance(
  data: Omit<PerformanceRecord, "id" | "engagement" | "title">
): Promise<PerformanceRecord> {
  return request("/api/performance", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function updatePerformance(
  id: string,
  data: Omit<PerformanceRecord, "id" | "engagement" | "title">
): Promise<PerformanceRecord> {
  return request(`/api/performance/${id}`, {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export async function deletePerformance(id: string): Promise<{ deleted: string }> {
  return request(`/api/performance/${id}`, { method: "DELETE" });
}

export async function getResumes(): Promise<{ resumes: Resume[]; count: number }> {
  return request("/api/resumes");
}

export async function uploadResume(file: File): Promise<Resume> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_URL}/api/resumes/upload`, {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error((body as { detail?: string }).detail || `Upload failed: ${res.status}`);
  }
  return res.json() as Promise<Resume>;
}

export async function setPrimaryResume(id: string): Promise<Resume> {
  return request(`/api/resumes/${id}/primary`, { method: "POST" });
}

export async function deleteResume(id: string): Promise<{ deleted: string }> {
  return request(`/api/resumes/${id}`, { method: "DELETE" });
}

export async function getProfileSummary(): Promise<{ summary: string }> {
  return request("/api/resumes/profile-summary");
}

/** The user's own details (CareerReach AI step 1: the platform asks
 *  each user who they are, instead of hardcoding one person).
 *  The backend stores `title` and project `summary`/`github`; the
 *  setup form uses `headline` and `description`/`url` — convert here
 *  so the page never has to know about the stored shape. */
function githubUsername(value: string): string {
  const trimmed = (value || "").trim();
  if (!trimmed) return "";
  if (trimmed.includes("github.com/")) {
    return trimmed.split("github.com/")[1].replace(/\/.*$/, "").trim();
  }
  return trimmed;
}

export async function getProfile(): Promise<Profile> {
  const raw = await request<Record<string, unknown>>("/api/profile");
  const projects = Array.isArray(raw.projects) ? raw.projects : [];
  return {
    name: String(raw.name || ""),
    headline: String(raw.headline || raw.title || ""),
    location: String(raw.location || ""),
    email: String(raw.email || ""),
    linkedin: String(raw.linkedin || ""),
    github: githubUsername(String(raw.github || "")),
    skills: Array.isArray(raw.skills) ? (raw.skills as string[]) : [],
    projects: projects.map((p) => {
      const project = p as Record<string, unknown>;
      return {
        name: String(project.name || ""),
        description: String(project.description || project.summary || ""),
        url: String(project.url || project.github || ""),
      };
    }),
  };
}

export async function saveProfile(profile: Profile): Promise<Profile> {
  const saved = await request<Record<string, unknown>>("/api/profile", {
    method: "PUT",
    body: JSON.stringify(profile),
  });
  // Reuse the same mapping on the way back.
  const projects = Array.isArray(saved.projects) ? saved.projects : [];
  return {
    name: String(saved.name || ""),
    headline: String(saved.headline || saved.title || ""),
    location: String(saved.location || ""),
    email: String(saved.email || ""),
    linkedin: String(saved.linkedin || ""),
    github: githubUsername(String(saved.github || "")),
    skills: Array.isArray(saved.skills) ? (saved.skills as string[]) : [],
    projects: projects.map((p) => {
      const project = p as Record<string, unknown>;
      return {
        name: String(project.name || ""),
        description: String(project.description || project.summary || ""),
        url: String(project.url || project.github || ""),
      };
    }),
  };
}

export async function getProjects(username?: string): Promise<{
  name: string;
  title: string;
  location: string;
  linkedin: string;
  github: string;
  portfolio: string;
  projects: { name: string; summary: string; github?: string }[];
  github_repos: { name: string; url: string; description: string; language: string }[];
  github_live: boolean;
}> {
  const query = username ? `?username=${encodeURIComponent(username)}` : "";
  return request(`/api/projects${query}`);
}

export async function downloadResume(resume: Resume): Promise<void> {
  // A plain link cannot send the auth header, so download with
  // fetch (which sends the JWT or the legacy token) and save the
  // file from the blob.
  const res = await fetch(`${API_URL}/api/resumes/${resume.id}/download`, {
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error("Download failed.");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = resume.filename;
  a.click();
  URL.revokeObjectURL(url);
}

/** Sign up / log in. On success the JWT and the user are stored in
 *  localStorage, so every later request is that user's own data. */
export async function register(email: string, password: string, name: string): Promise<AuthResponse> {
  const result = await request<AuthResponse>("/api/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password, name }),
  });
  window.localStorage.setItem(TOKEN_KEY, result.token);
  window.localStorage.setItem(USER_KEY, JSON.stringify(result.user));
  return result;
}

export async function login(email: string, password: string): Promise<AuthResponse> {
  const result = await request<AuthResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  window.localStorage.setItem(TOKEN_KEY, result.token);
  window.localStorage.setItem(USER_KEY, JSON.stringify(result.user));
  return result;
}

export function logout(): void {
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
}

export async function getMe(): Promise<AuthUser> {
  return request<AuthUser>("/api/auth/me");
}

/** Per-user API keys: the backend never returns a key value, only
 *  whether each one is set. Save sends only the fields the caller
 *  passes — an empty string clears that key, a missing field leaves
 *  it alone. */
export async function getApiKeys(): Promise<ApiKeyStatus> {
  return request("/api/settings/keys");
}

export async function saveApiKeys(patch: ApiKeyUpdate): Promise<ApiKeyStatus> {
  return request("/api/settings/keys", {
    method: "PUT",
    body: JSON.stringify(patch),
  });
}

export async function clearApiKeys(): Promise<ApiKeyStatus> {
  return request("/api/settings/keys", { method: "DELETE" });
}

export async function getHealth(): Promise<{ status: string }> {
  const res = await fetch(`${API_URL}/health`);
  if (!res.ok) throw new Error("Backend not reachable");
  return res.json();
}

/** Demo mode is a real switch, not a stuck checkbox (v1 bug).
 *  Stored in localStorage; pages listen for "reach-demo-change". */
export function getDemo(): boolean {
  if (typeof window === "undefined") return true;
  return window.localStorage.getItem("reach-demo") !== "false";
}

export function setDemo(value: boolean): void {
  window.localStorage.setItem("reach-demo", String(value));
  window.dispatchEvent(new Event("reach-demo-change"));
}
