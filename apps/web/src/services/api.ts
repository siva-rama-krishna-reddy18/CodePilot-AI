import axios from "axios";
import type { AgentRun, Approval, Issue, Repository, User } from "@/types/api";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "",
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("access_token");
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

export const authApi = {
  getAuthorizeUrl: () => api.get<{ url: string }>("/api/v1/auth/github/authorize"),

  callback: (code: string) =>
    api.post<{ access_token: string; user: User }>("/api/v1/auth/github/callback", null, {
      params: { code },
    }),

  getMe: () => api.get<User>("/api/v1/auth/me"),
};

export const repoApi = {
  list: () => api.get<Repository[]>("/api/v1/repositories"),

  get: (id: string) => api.get<Repository>(`/api/v1/repositories/${id}`),

  syncIssues: (id: string) => api.post(`/api/v1/repositories/${id}/sync-issues`),

  listIssues: (id: string, state = "open") =>
    api.get<Issue[]>(`/api/v1/repositories/${id}/issues`, { params: { state } }),
};

export const runApi = {
  create: (repositoryId: string, issueNumber: number) =>
    api.post<AgentRun>("/api/v1/runs", {
      repository_id: repositoryId,
      issue_number: issueNumber,
    }),

  list: (skip = 0, limit = 20) =>
    api.get<{ runs: AgentRun[]; total: number }>("/api/v1/runs", {
      params: { skip, limit },
    }),

  get: (id: string) => api.get<AgentRun>(`/api/v1/runs/${id}`),

  getPlan: (id: string) =>
    api.get<{ plan: Record<string, unknown> | null }>(`/api/v1/runs/${id}/plan`),

  getDiff: (id: string) =>
    api.get<{ patch: string | null; changed_files: string[] | null }>(
      `/api/v1/runs/${id}/diff`
    ),

  getTests: (id: string) =>
    api.get<{ test_results: Record<string, unknown> | null }>(`/api/v1/runs/${id}/tests`),

  getReview: (id: string) =>
    api.get<{ review_results: Record<string, unknown> | null }>(
      `/api/v1/runs/${id}/review`
    ),

  submitApproval: (id: string, decision: string, reason?: string) =>
    api.post<Approval>(`/api/v1/runs/${id}/approvals`, { decision, reason }),

  listApprovals: (id: string) =>
    api.get<Approval[]>(`/api/v1/runs/${id}/approvals`),
};

export const githubApi = {
  addInstallation: (installationId: number) =>
    api.post("/api/v1/github/installations", null, {
      params: { installation_id: installationId },
    }),

  syncInstallations: () =>
    api.post<{ installations_synced: number; repositories_added: string[] }>(
      "/api/v1/github/sync-installations"
    ),
};

export default api;
