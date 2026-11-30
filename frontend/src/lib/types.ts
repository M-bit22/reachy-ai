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
  };
  comments: string[];
};
