import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  GitBranch,
  RefreshCw,
  PlayCircle,
  Tag,
  Lock,
  Globe,
  ArrowLeft,
} from "lucide-react";
import { repoApi, runApi } from "@/services/api";
import type { Issue } from "@/types/api";

export default function RepositoryPage() {
  const { repoId } = useParams<{ repoId: string }>();
  const queryClient = useQueryClient();
  const [selectedIssue, setSelectedIssue] = useState<Issue | null>(null);

  const { data: repo, isLoading: repoLoading } = useQuery({
    queryKey: ["repository", repoId],
    queryFn: () => repoApi.get(repoId!).then((r) => r.data),
    enabled: !!repoId,
  });

  const { data: issues, isLoading: issuesLoading } = useQuery({
    queryKey: ["issues", repoId],
    queryFn: () => repoApi.listIssues(repoId!).then((r) => r.data),
    enabled: !!repoId,
  });

  const syncMutation = useMutation({
    mutationFn: () => repoApi.syncIssues(repoId!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["issues", repoId] });
    },
  });

  const createRunMutation = useMutation({
    mutationFn: (issue: Issue) =>
      runApi.create(issue.repository_id, issue.github_issue_number),
  });

  const handleStartRun = (issue: Issue) => {
    createRunMutation.mutate(issue, {
      onSuccess: () => {
        queryClient.invalidateQueries({ queryKey: ["runs"] });
        setSelectedIssue(null);
      },
    });
  };

  if (repoLoading) {
    return <p className="text-muted-foreground">Loading repository...</p>;
  }

  if (!repo) {
    return <p className="text-muted-foreground">Repository not found.</p>;
  }

  return (
    <div>
      <Link
        to="/"
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground mb-6"
      >
        <ArrowLeft className="h-4 w-4" /> Back to Dashboard
      </Link>

      <div className="bg-card border rounded-lg p-6 mb-8">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <GitBranch className="h-8 w-8 text-primary" />
            <div>
              <h1 className="text-2xl font-bold">{repo.full_name}</h1>
              {repo.description && (
                <p className="text-muted-foreground mt-1">{repo.description}</p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2">
            {repo.private ? (
              <span className="inline-flex items-center gap-1 text-xs bg-muted px-2 py-1 rounded">
                <Lock className="h-3 w-3" /> Private
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 text-xs bg-muted px-2 py-1 rounded">
                <Globe className="h-3 w-3" /> Public
              </span>
            )}
          </div>
        </div>
        <div className="flex gap-4 mt-4 text-sm text-muted-foreground">
          {repo.language && (
            <span className="inline-flex items-center gap-1">
              <span className="h-3 w-3 rounded-full bg-primary" />
              {repo.language}
            </span>
          )}
          <span>Branch: {repo.default_branch}</span>
          <span>Status: {repo.status}</span>
        </div>
      </div>

      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold">Issues</h2>
        <button
          onClick={() => syncMutation.mutate()}
          disabled={syncMutation.isPending}
          className="inline-flex items-center gap-2 px-3 py-2 text-sm rounded-md border hover:bg-accent transition-colors disabled:opacity-50"
        >
          <RefreshCw
            className={`h-4 w-4 ${syncMutation.isPending ? "animate-spin" : ""}`}
          />
          {syncMutation.isPending ? "Syncing..." : "Sync Issues"}
        </button>
      </div>

      {issuesLoading ? (
        <p className="text-muted-foreground">Loading issues...</p>
      ) : issues?.length === 0 ? (
        <div className="bg-card border rounded-lg p-8 text-center">
          <p className="text-muted-foreground">
            No open issues found. Sync to fetch the latest from GitHub.
          </p>
        </div>
      ) : (
        <div className="space-y-2">
          {issues?.map((issue) => (
            <div
              key={issue.id}
              className={`bg-card border rounded-lg p-4 transition-colors ${
                selectedIssue?.id === issue.id
                  ? "ring-2 ring-primary"
                  : "hover:border-primary/40"
              }`}
            >
              <div className="flex items-start justify-between">
                <button
                  onClick={() =>
                    setSelectedIssue(
                      selectedIssue?.id === issue.id ? null : issue
                    )
                  }
                  className="text-left flex-1"
                >
                  <div className="flex items-center gap-2">
                    <span className="font-medium">
                      #{issue.github_issue_number}
                    </span>
                    <span className="font-medium">{issue.title}</span>
                  </div>
                  <div className="flex items-center gap-2 mt-1">
                    {issue.labels?.map((label) => (
                      <span
                        key={label}
                        className="inline-flex items-center gap-1 text-xs bg-muted px-2 py-0.5 rounded"
                      >
                        <Tag className="h-3 w-3" />
                        {label}
                      </span>
                    ))}
                    {issue.author && (
                      <span className="text-xs text-muted-foreground">
                        by {issue.author}
                      </span>
                    )}
                  </div>
                </button>

                <button
                  onClick={() => handleStartRun(issue)}
                  disabled={createRunMutation.isPending}
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-sm bg-primary text-primary-foreground rounded-md hover:opacity-90 transition-opacity disabled:opacity-50 ml-4 shrink-0"
                >
                  <PlayCircle className="h-4 w-4" />
                  Start Run
                </button>
              </div>

              {selectedIssue?.id === issue.id && issue.body && (
                <div className="mt-4 pt-4 border-t">
                  <pre className="text-sm text-muted-foreground whitespace-pre-wrap font-sans">
                    {issue.body}
                  </pre>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {createRunMutation.isSuccess && (
        <div className="fixed bottom-6 right-6 bg-card border rounded-lg p-4 shadow-lg">
          <p className="text-sm font-medium">Run created!</p>
          <Link
            to={`/runs/${createRunMutation.data.data.id}`}
            className="text-sm text-primary hover:underline"
          >
            View run details
          </Link>
        </div>
      )}
    </div>
  );
}
