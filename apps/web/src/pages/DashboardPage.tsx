import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  GitBranch,
  AlertCircle,
  CheckCircle2,
  XCircle,
  Clock,
  FolderGit2,
  RefreshCw,
} from "lucide-react";
import { repoApi, runApi, githubApi } from "@/services/api";

export default function DashboardPage() {
  const queryClient = useQueryClient();
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);

  const { data: repos, isLoading: reposLoading } = useQuery({
    queryKey: ["repositories"],
    queryFn: () => repoApi.list().then((r) => r.data),
  });

  const { data: runsData, isLoading: runsLoading } = useQuery({
    queryKey: ["runs"],
    queryFn: () => runApi.list(0, 10).then((r) => r.data),
  });

  const handleSyncRepos = async () => {
    setSyncing(true);
    setSyncMessage(null);
    try {
      const res = await githubApi.syncInstallations();
      const added = res.data.repositories_added;
      setSyncMessage(
        added.length > 0
          ? `Added ${added.length} repo(s): ${added.join(", ")}`
          : "All repositories are already synced."
      );
      queryClient.invalidateQueries({ queryKey: ["repositories"] });
    } catch (err) {
      setSyncMessage("Failed to sync. Check that the GitHub App is installed.");
      console.error(err);
    } finally {
      setSyncing(false);
    }
  };

  const runs = runsData?.runs ?? [];
  const completedRuns = runs.filter((r) => r.status === "completed").length;
  const failedRuns = runs.filter((r) => r.status === "failed").length;
  const pendingApprovals = runs.filter(
    (r) =>
      r.status === "awaiting_plan_approval" ||
      r.status === "awaiting_publish_approval"
  ).length;

  return (
    <div>
      <h1 className="text-3xl font-bold mb-8">Dashboard</h1>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatCard
          icon={<FolderGit2 className="h-5 w-5" />}
          label="Repositories"
          value={repos?.length ?? 0}
          loading={reposLoading}
        />
        <StatCard
          icon={<CheckCircle2 className="h-5 w-5 text-green-500" />}
          label="Successful Runs"
          value={completedRuns}
          loading={runsLoading}
        />
        <StatCard
          icon={<XCircle className="h-5 w-5 text-red-500" />}
          label="Failed Runs"
          value={failedRuns}
          loading={runsLoading}
        />
        <StatCard
          icon={<Clock className="h-5 w-5 text-yellow-500" />}
          label="Pending Approvals"
          value={pendingApprovals}
          loading={runsLoading}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="bg-card border rounded-lg p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold">Connected Repositories</h2>
            <button
              onClick={handleSyncRepos}
              disabled={syncing}
              className="flex items-center gap-2 text-sm bg-primary text-primary-foreground rounded-md px-3 py-1.5 hover:opacity-90 transition-opacity disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
              {syncing ? "Syncing..." : "Sync GitHub Repos"}
            </button>
          </div>
          {syncMessage && (
            <p className="text-sm text-muted-foreground mb-3 bg-accent p-2 rounded">{syncMessage}</p>
          )}
          {reposLoading ? (
            <p className="text-muted-foreground">Loading...</p>
          ) : repos?.length === 0 ? (
            <p className="text-muted-foreground">
              No repositories connected yet. Click "Sync GitHub Repos" above after
              installing the GitHub App.
            </p>
          ) : (
            <div className="space-y-3">
              {repos?.map((repo) => (
                <Link
                  key={repo.id}
                  to={`/repositories/${repo.id}`}
                  className="flex items-center gap-3 p-3 rounded-md hover:bg-accent transition-colors"
                >
                  <GitBranch className="h-4 w-4 text-muted-foreground" />
                  <div>
                    <p className="font-medium">{repo.full_name}</p>
                    <p className="text-sm text-muted-foreground">
                      {repo.language ?? "Unknown"} &middot; {repo.status}
                    </p>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="bg-card border rounded-lg p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold">Recent Runs</h2>
            <Link
              to="/runs"
              className="text-sm text-primary hover:underline"
            >
              View all
            </Link>
          </div>
          {runsLoading ? (
            <p className="text-muted-foreground">Loading...</p>
          ) : runs.length === 0 ? (
            <p className="text-muted-foreground">
              No runs yet. Select a repository and issue to start.
            </p>
          ) : (
            <div className="space-y-3">
              {runs.slice(0, 5).map((run) => (
                <Link
                  key={run.id}
                  to={`/runs/${run.id}`}
                  className="flex items-center justify-between p-3 rounded-md hover:bg-accent transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <StatusIcon status={run.status} />
                    <div>
                      <p className="font-medium">
                        Issue #{run.issue_number}
                      </p>
                      <p className="text-sm text-muted-foreground">
                        {run.current_stage ?? run.status}
                      </p>
                    </div>
                  </div>
                  <span className="text-xs text-muted-foreground">
                    {new Date(run.created_at).toLocaleDateString()}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
  loading,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  loading: boolean;
}) {
  return (
    <div className="bg-card border rounded-lg p-6">
      <div className="flex items-center gap-2 text-muted-foreground mb-2">
        {icon}
        <span className="text-sm">{label}</span>
      </div>
      <p className="text-3xl font-bold">{loading ? "-" : value}</p>
    </div>
  );
}

function StatusIcon({ status }: { status: string }) {
  switch (status) {
    case "completed":
      return <CheckCircle2 className="h-4 w-4 text-green-500" />;
    case "failed":
    case "cancelled":
      return <XCircle className="h-4 w-4 text-red-500" />;
    case "awaiting_plan_approval":
    case "awaiting_publish_approval":
      return <AlertCircle className="h-4 w-4 text-yellow-500" />;
    default:
      return <Clock className="h-4 w-4 text-blue-500" />;
  }
}
