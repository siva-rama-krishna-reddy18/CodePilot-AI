import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  XCircle,
  Clock,
  AlertCircle,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { runApi } from "@/services/api";

const PAGE_SIZE = 20;

export default function RunsPage() {
  const [page, setPage] = useState(0);

  const { data, isLoading } = useQuery({
    queryKey: ["runs", page],
    queryFn: () => runApi.list(page * PAGE_SIZE, PAGE_SIZE).then((r) => r.data),
  });

  const runs = data?.runs ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.ceil(total / PAGE_SIZE);

  return (
    <div>
      <h1 className="text-3xl font-bold mb-8">Agent Runs</h1>

      {isLoading ? (
        <p className="text-muted-foreground">Loading runs...</p>
      ) : runs.length === 0 ? (
        <div className="bg-card border rounded-lg p-8 text-center">
          <p className="text-muted-foreground">
            No runs yet. Go to a repository and start a run on an issue.
          </p>
        </div>
      ) : (
        <>
          <div className="bg-card border rounded-lg overflow-hidden">
            <table className="w-full">
              <thead>
                <tr className="border-b text-left text-sm text-muted-foreground">
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Issue</th>
                  <th className="px-4 py-3 font-medium">Stage</th>
                  <th className="px-4 py-3 font-medium">Model</th>
                  <th className="px-4 py-3 font-medium">Cost</th>
                  <th className="px-4 py-3 font-medium">Created</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <tr
                    key={run.id}
                    className="border-b last:border-b-0 hover:bg-accent/50 transition-colors"
                  >
                    <td className="px-4 py-3">
                      <StatusBadge status={run.status} />
                    </td>
                    <td className="px-4 py-3">
                      <Link
                        to={`/runs/${run.id}`}
                        className="font-medium text-primary hover:underline"
                      >
                        Issue #{run.issue_number}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-sm text-muted-foreground">
                      {run.current_stage ?? "-"}
                    </td>
                    <td className="px-4 py-3 text-sm text-muted-foreground">
                      {run.model_name}
                    </td>
                    <td className="px-4 py-3 text-sm text-muted-foreground">
                      {run.estimated_cost != null
                        ? `$${run.estimated_cost.toFixed(4)}`
                        : "-"}
                    </td>
                    <td className="px-4 py-3 text-sm text-muted-foreground">
                      {new Date(run.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-between mt-4">
              <p className="text-sm text-muted-foreground">
                Showing {page * PAGE_SIZE + 1}–
                {Math.min((page + 1) * PAGE_SIZE, total)} of {total}
              </p>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  disabled={page === 0}
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-sm rounded-md border hover:bg-accent disabled:opacity-50 transition-colors"
                >
                  <ChevronLeft className="h-4 w-4" /> Prev
                </button>
                <span className="text-sm text-muted-foreground">
                  Page {page + 1} of {totalPages}
                </span>
                <button
                  onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                  disabled={page >= totalPages - 1}
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-sm rounded-md border hover:bg-accent disabled:opacity-50 transition-colors"
                >
                  Next <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  let icon: React.ReactNode;
  let label: string;
  let cls: string;

  switch (status) {
    case "completed":
      icon = <CheckCircle2 className="h-3.5 w-3.5" />;
      label = "Completed";
      cls = "bg-green-500/10 text-green-600";
      break;
    case "failed":
      icon = <XCircle className="h-3.5 w-3.5" />;
      label = "Failed";
      cls = "bg-red-500/10 text-red-600";
      break;
    case "cancelled":
      icon = <XCircle className="h-3.5 w-3.5" />;
      label = "Cancelled";
      cls = "bg-muted text-muted-foreground";
      break;
    case "awaiting_plan_approval":
      icon = <AlertCircle className="h-3.5 w-3.5" />;
      label = "Plan Approval";
      cls = "bg-yellow-500/10 text-yellow-600";
      break;
    case "awaiting_publish_approval":
      icon = <AlertCircle className="h-3.5 w-3.5" />;
      label = "Publish Approval";
      cls = "bg-yellow-500/10 text-yellow-600";
      break;
    default:
      icon = <Clock className="h-3.5 w-3.5" />;
      label = status.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
      cls = "bg-blue-500/10 text-blue-600";
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-1 text-xs font-medium rounded-full ${cls}`}
    >
      {icon}
      {label}
    </span>
  );
}
