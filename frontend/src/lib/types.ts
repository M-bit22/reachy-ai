export type Trend = {
  title: string;
  summary: string;
  sources: { title: string; url: string }[];
  published_date: string | null;
  sample: boolean;
  relevance_score: number;
  freshness_score: number;
  score: number;
  already_used_today?: boolean;
};

export type TrendsResult = {
  demo: boolean;
  sample: boolean;
  trends: Trend[];
  category?: string;
  // True when the trends came from the 6-hour cache (no Tavily call).
  cached?: boolean;
  // ISO timestamp of the last live fetch, or null when never fetched.
  last_refresh?: string | null;
  note?: string;
};

export type Draft = {
  id: string;
  date: string;
  trend: string;
  text: string;
  sources: { title: string; url: string }[];
  sample: boolean;
  status: "draft" | "approved" | "scheduled" | "posted";
  quality_score?: number;
  model?: string;
};

export type WorkflowStep = {
  name: string;
  status: "done" | "skipped" | "failed";
  detail: string;
  seconds: number;
};

export type WorkflowResult = {
  trend: Trend;
  draft: Draft | null;
  duplicate: boolean;
  steps: WorkflowStep[];
  check: { passed: boolean; issues: string[]; warnings: string[] };
  quality: { score: number; grade: string; breakdown: Record<string, number>; issues: string[] };
  revised: boolean;
  seconds: number;
};

export type Stats = {
  total_drafts: number;
  by_status: Record<string, number>;
  sample_drafts: number;
  live_drafts: number;
  projects: number;
};

export type Project = {
  name: string;
  summary: string;
  github?: string;
};

export type CommentResult = {
  analysis: {
    intent: string;
    topic: string;
    tone: string;
    word_count: number;
    suggested_approach: string;
    is_question?: boolean;
    question?: string;
    post_topic?: string;
  };
  comments: string[];
};

export type JobCategory =
  | "all"
  | "ai"
  | "software"
  | "hardware"
  | "data"
  | "web"
  | "devops"
  | "cybersecurity";

export const JOB_CATEGORIES: { value: JobCategory; label: string }[] = [
  { value: "all", label: "All" },
  { value: "ai", label: "AI & ML" },
  { value: "software", label: "Software" },
  { value: "hardware", label: "Hardware & Embedded" },
  { value: "data", label: "Data" },
  { value: "web", label: "Web & Mobile" },
  { value: "devops", label: "DevOps & Cloud" },
  { value: "cybersecurity", label: "Cybersecurity" },
];

export type TrendCategory = "all" | "ai" | "software" | "hardware";

export const TREND_CATEGORIES: { value: TrendCategory; label: string }[] = [
  { value: "all", label: "All" },
  { value: "ai", label: "AI" },
  { value: "software", label: "Software" },
  { value: "hardware", label: "Hardware" },
];

export type Resume = {
  id: string;
  filename: string;
  uploaded_date: string;
  size: number;
  is_primary: boolean;
  note?: string;
};

export type Job = {
  id: string;
  title: string;
  company: string;
  url: string;
  source: string;
  location: string;
  salary: string;
  published_date: string;
  summary: string;
  found_date: string;
  match_score: number;
  match_reasons: string[];
  status: "new" | "saved" | "applied" | "closed";
  sample: boolean;
  note?: string;
  category?: string;
};

export type JobsResult = {
  demo: boolean;
  sample: boolean;
  jobs: Job[];
  count: number;
  note: string;
  category?: string;
  // True when the refresh was served from the 6-hour cache (no Tavily call).
  cached?: boolean;
  // How many genuinely new jobs this refresh found (0 when cached).
  new_count?: number;
  // ISO timestamp of the last live fetch, or null when never fetched.
  last_refresh?: string | null;
  refreshed_at?: string | null;
};

export type CoverLetterResult = {
  job_id: string;
  title: string;
  company: string;
  cover_letter: string;
  model: string;
  sample: boolean;
  saved?: boolean;
};

export type SavedCoverLetter = {
  job_id: string;
  title: string;
  company: string;
  cover_letter: string;
  model: string;
  created: string;
};

export type ProjectInput = {
  name: string;
  description: string;
  url: string;
};

export type Profile = {
  name: string;
  headline: string;
  location: string;
  email: string;
  linkedin: string;
  github: string;
  skills: string[];
  projects: ProjectInput[];
};

export type PerformanceRecord = {
  id: string;
  draft_id: string;
  title: string;
  post_text: string;
  posted_date: string;
  views: number;
  likes: number;
  comments: number;
  reposts: number;
  link: string;
  notes: string;
  engagement: number;
};

export type PerformanceSummary = {
  total_posts: number;
  total_views: number;
  total_likes: number;
  total_comments: number;
  avg_views: number;
  avg_engagement: number;
  best_by_views: PerformanceRecord | null;
  best_by_engagement: PerformanceRecord | null;
};

export type PerformanceResult = {
  records: PerformanceRecord[];
  count: number;
  summary: PerformanceSummary;
};

export type AuthUser = {
  id: string;
  email: string;
  name: string;
};

export type AuthResponse = {
  token: string;
  user: AuthUser;
};

/** Per-user API keys: Reachy runs on the user's own Tavily + Gemini
 *  keys when set, else the shared server keys. Key values are never
 *  sent back to the browser — only whether each one is set (and, at
 *  most, its last 4 characters, masked). */
export type ApiKeyStatus = {
  tavily_set: boolean;
  gemini_set: boolean;
  tavily_hint?: string;
  gemini_hint?: string;
  gemini_model: string;
  source: "own" | "shared";
};

/** Partial update: only the fields present are touched. An empty
 *  string clears that key; a missing field leaves it alone. */
export type ApiKeyUpdate = {
  tavily_api_key?: string | null;
  gemini_api_key?: string | null;
  gemini_model?: string | null;
};
