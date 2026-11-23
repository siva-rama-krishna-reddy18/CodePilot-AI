export interface User {
  id: string;
  github_id: number;
  username: string;
  email: string | null;
  avatar_url: string | null;
}

export interface Repository {
  id: string;
  github_id: number;
  full_name: string;
  name: string;
  owner: string;
  default_branch: string;
  language: string | null;
  description: string | null;
  private: boolean;
  status: string;
  created_at: string;
}

export interface Issue {
  id: string;
  repository_id: string;
  github_issue_number: number;
  title: string;
  body: string | null;
  state: string;
  labels: string[] | null;
  author: string | null;
  created_at: string;
}

export interface AgentRun {
  id: string;
  repository_id: string;
  issue_number: number;
  status: string;
  current_stage: string | null;
  implementation_plan: Record<string, unknown> | null;
  changed_files: string[] | null;
  test_results: Record<string, unknown> | null;
  review_results: Record<string, unknown> | null;
  pull_request_url: string | null;
  model_provider: string;
  model_name: string;
  total_tokens: number;
  estimated_cost: number | null;
  retry_count: number;
  errors: string[] | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface Approval {
  id: string;
  run_id: string;
  approval_type: string;
  decision: string;
  reason: string | null;
  decided_at: string | null;
  created_at: string;
}

export type RunStatus =
  | "pending"
  | "analyzing_repository"
  | "analyzing_issue"
  | "planning"
  | "awaiting_plan_approval"
  | "implementing"
  | "testing"
  | "reviewing"
  | "awaiting_publish_approval"
  | "publishing"
  | "completed"
  | "failed"
  | "cancelled";
