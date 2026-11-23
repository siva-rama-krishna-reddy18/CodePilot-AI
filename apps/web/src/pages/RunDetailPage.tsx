import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  CheckCircle2,
  XCircle,
  Clock,
  AlertCircle,
  FileText,
  Code2,
  TestTube2,
  Search,
  ExternalLink,
} from "lucide-react";
import { runApi } from "@/services/api";

type Tab = "plan" | "diff" | "tests" | "review";

export default function RunDetailPage() {
  const { runId } = useParams<{ runId: string }>();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<Tab>("plan");
  const [approvalReason, setApprovalReason] = useState("");

  const { data: run, isLoading } = useQuery({
    queryKey: ["run", runId],
    queryFn: () => runApi.get(runId!).then((r) => r.data),
    enabled: !!runId,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (!status) return false;
      if (
        status === "completed" ||
        status === "failed" ||
        status === "cancelled"
      )
        return false;
      return 3000;
    },
  });

  const { data: planData } = useQuery({
    queryKey: ["run-plan", runId],
    queryFn: () => runApi.getPlan(runId!).then((r) => r.data),
    enabled: !!runId,
    refetchInterval: (query) => {
      if (query.state.data?.plan) return false;
      return 3000;
    },
  });

  const { data: diffData } = useQuery({
    queryKey: ["run-diff", runId],
    queryFn: () => runApi.getDiff(runId!).then((r) => r.data),
    enabled: !!runId,
  });

  const { data: testData } = useQuery({
    queryKey: ["run-tests", runId],
    queryFn: () => runApi.getTests(runId!).then((r) => r.data),
    enabled: !!runId,
  });

  const { data: reviewData } = useQuery({
    queryKey: ["run-review", runId],
    queryFn: () => runApi.getReview(runId!).then((r) => r.data),
    enabled: !!runId,
  });

  const { data: approvals } = useQuery({
    queryKey: ["run-approvals", runId],
    queryFn: () => runApi.listApprovals(runId!).then((r) => r.data),
    enabled: !!runId,
  });

  const approvalMutation = useMutation({
    mutationFn: (decision: string) =>
      runApi.submitApproval(runId!, decision, approvalReason || undefined),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["run", runId] });
      queryClient.invalidateQueries({ queryKey: ["run-approvals", runId] });
      setApprovalReason("");
    },
  });

  if (isLoading) {
    return <p className="text-muted-foreground">Loading run details...</p>;
  }

  if (!run) {
    return <p className="text-muted-foreground">Run not found.</p>;
  }

  const needsApproval =
    run.status === "awaiting_plan_approval" ||
    run.status === "awaiting_publish_approval";

  const tabs: { key: Tab; label: string; icon: React.ReactNode }[] = [
    { key: "plan", label: "Plan", icon: <FileText className="h-4 w-4" /> },
    { key: "diff", label: "Changes", icon: <Code2 className="h-4 w-4" /> },
    { key: "tests", label: "Tests", icon: <TestTube2 className="h-4 w-4" /> },
    { key: "review", label: "Review", icon: <Search className="h-4 w-4" /> },
  ];

  return (
    <div>
      <Link
        to="/runs"
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground mb-6"
      >
        <ArrowLeft className="h-4 w-4" /> Back to Runs
      </Link>

      <div className="bg-card border rounded-lg p-6 mb-6">
        <div className="flex items-start justify-between">
          <div>
            <h1 className="text-2xl font-bold">
              Run — Issue #{run.issue_number}
            </h1>
            <p className="text-sm text-muted-foreground mt-1">
              Created {new Date(run.created_at).toLocaleString()}
              {run.completed_at &&
                ` · Completed ${new Date(run.completed_at).toLocaleString()}`}
            </p>
          </div>
          <StatusBadge status={run.status} />
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-6">
          <InfoItem label="Stage" value={run.current_stage ?? "-"} />
          <InfoItem label="Model" value={run.model_name} />
          <InfoItem
            label="Tokens"
            value={run.total_tokens.toLocaleString()}
          />
          <InfoItem
            label="Cost"
            value={
              run.estimated_cost != null
                ? `$${run.estimated_cost.toFixed(4)}`
                : "-"
            }
          />
        </div>

        {run.pull_request_url && (
          <a
            href={run.pull_request_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 mt-4 text-sm text-primary hover:underline"
          >
            <ExternalLink className="h-4 w-4" /> View Pull Request
          </a>
        )}

        {run.errors && run.errors.length > 0 && (
          <div className="mt-4 p-3 bg-red-500/10 border border-red-500/20 rounded-md">
            <p className="text-sm font-medium text-red-600 mb-1">Errors</p>
            {run.errors.map((err, i) => (
              <p key={i} className="text-sm text-red-500">
                {err}
              </p>
            ))}
          </div>
        )}
      </div>

      {needsApproval && (
        <div className="bg-yellow-500/10 border border-yellow-500/30 rounded-lg p-6 mb-6">
          <h2 className="text-lg font-semibold mb-2">
            {run.status === "awaiting_plan_approval"
              ? "Plan Approval Required"
              : "Publish Approval Required"}
          </h2>
          <p className="text-sm text-muted-foreground mb-4">
            {run.status === "awaiting_plan_approval"
              ? "Review the implementation plan below and approve to continue with code generation."
              : "Review the generated changes and approve to create the pull request."}
          </p>
          <div className="mb-4">
            <textarea
              value={approvalReason}
              onChange={(e) => setApprovalReason(e.target.value)}
              placeholder="Reason (optional)"
              className="w-full p-2 text-sm bg-background border rounded-md resize-none h-20"
            />
          </div>
          <div className="flex gap-3">
            <button
              onClick={() => approvalMutation.mutate("approved")}
              disabled={approvalMutation.isPending}
              className="inline-flex items-center gap-2 px-4 py-2 text-sm bg-green-600 text-white rounded-md hover:bg-green-700 transition-colors disabled:opacity-50"
            >
              <CheckCircle2 className="h-4 w-4" /> Approve
            </button>
            <button
              onClick={() => approvalMutation.mutate("rejected")}
              disabled={approvalMutation.isPending}
              className="inline-flex items-center gap-2 px-4 py-2 text-sm bg-red-600 text-white rounded-md hover:bg-red-700 transition-colors disabled:opacity-50"
            >
              <XCircle className="h-4 w-4" /> Reject
            </button>
          </div>
        </div>
      )}

      {approvals && approvals.length > 0 && (
        <div className="bg-card border rounded-lg p-6 mb-6">
          <h2 className="text-lg font-semibold mb-3">Approval History</h2>
          <div className="space-y-2">
            {approvals.map((a) => (
              <div
                key={a.id}
                className="flex items-center justify-between text-sm"
              >
                <div className="flex items-center gap-2">
                  {a.decision === "approved" ? (
                    <CheckCircle2 className="h-4 w-4 text-green-500" />
                  ) : (
                    <XCircle className="h-4 w-4 text-red-500" />
                  )}
                  <span className="font-medium capitalize">
                    {a.approval_type.replace(/_/g, " ")}
                  </span>
                  <span className="text-muted-foreground">
                    — {a.decision}
                  </span>
                </div>
                {a.decided_at && (
                  <span className="text-muted-foreground">
                    {new Date(a.decided_at).toLocaleString()}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="border-b mb-6">
        <div className="flex gap-1">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                activeTab === tab.key
                  ? "border-primary text-foreground"
                  : "border-transparent text-muted-foreground hover:text-foreground"
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <div className="bg-card border rounded-lg p-6">
        {activeTab === "plan" && <PlanTab data={planData?.plan} />}
        {activeTab === "diff" && (
          <DiffTab
            patch={diffData?.patch}
            changedFiles={diffData?.changed_files}
          />
        )}
        {activeTab === "tests" && (
          <TestsTab data={testData?.test_results} />
        )}
        {activeTab === "review" && (
          <ReviewTab data={reviewData?.review_results} />
        )}
      </div>
    </div>
  );
}

function PlanTab({ data }: { data?: Record<string, unknown> | null }) {
  if (!data) {
    return (
      <p className="text-muted-foreground">
        No implementation plan available yet.
      </p>
    );
  }

  const plan = data as {
    problem_summary?: string;
    root_cause_hypothesis?: string;
    relevant_files?: { path: string; reason: string }[];
    implementation_steps?: { step_number: number; description: string; file_path?: string; change_type: string }[];
    acceptance_criteria?: string[];
    test_strategy?: string;
    potential_risks?: string[];
    dependencies?: string[];
  };

  return (
    <div className="space-y-6 max-h-[600px] overflow-auto">
      {plan.problem_summary && (
        <section>
          <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-1">Problem Summary</h3>
          <p className="text-sm">{plan.problem_summary}</p>
        </section>
      )}

      {plan.root_cause_hypothesis && (
        <section>
          <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-1">Root Cause</h3>
          <p className="text-sm">{plan.root_cause_hypothesis}</p>
        </section>
      )}

      {plan.relevant_files && plan.relevant_files.length > 0 && (
        <section>
          <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-2">Relevant Files</h3>
          <div className="space-y-1">
            {plan.relevant_files.map((f, i) => (
              <div key={i} className="flex gap-2 text-sm">
                <code className="bg-muted px-1.5 py-0.5 rounded text-xs font-mono shrink-0">{f.path}</code>
                <span className="text-muted-foreground">{f.reason}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {plan.implementation_steps && plan.implementation_steps.length > 0 && (
        <section>
          <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-2">Implementation Steps</h3>
          <ol className="space-y-2">
            {plan.implementation_steps.map((step, i) => (
              <li key={i} className="flex gap-3 text-sm">
                <span className="bg-primary text-primary-foreground w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0">
                  {step.step_number || i + 1}
                </span>
                <div>
                  <p>{step.description}</p>
                  {step.file_path && (
                    <code className="text-xs text-muted-foreground font-mono">{step.file_path}</code>
                  )}
                  <span className="ml-2 text-xs bg-muted px-1.5 py-0.5 rounded capitalize">{step.change_type}</span>
                </div>
              </li>
            ))}
          </ol>
        </section>
      )}

      {plan.acceptance_criteria && plan.acceptance_criteria.length > 0 && (
        <section>
          <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-2">Acceptance Criteria</h3>
          <ul className="list-disc list-inside space-y-1 text-sm">
            {plan.acceptance_criteria.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
        </section>
      )}

      {plan.test_strategy && (
        <section>
          <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-1">Test Strategy</h3>
          <p className="text-sm">{plan.test_strategy}</p>
        </section>
      )}

      {plan.potential_risks && plan.potential_risks.length > 0 && (
        <section>
          <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-2">Potential Risks</h3>
          <ul className="list-disc list-inside space-y-1 text-sm text-yellow-600">
            {plan.potential_risks.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function DiffTab({
  patch,
  changedFiles,
}: {
  patch?: string | null;
  changedFiles?: string[] | null;
}) {
  if (!patch) {
    return (
      <p className="text-muted-foreground">No changes generated yet.</p>
    );
  }
  return (
    <div>
      {changedFiles && changedFiles.length > 0 && (
        <div className="mb-4">
          <p className="text-sm font-medium mb-2">
            Changed files ({changedFiles.length}):
          </p>
          <div className="flex flex-wrap gap-2">
            {changedFiles.map((f) => (
              <span
                key={f}
                className="text-xs bg-muted px-2 py-1 rounded font-mono"
              >
                {f}
              </span>
            ))}
          </div>
        </div>
      )}
      <pre className="text-sm whitespace-pre-wrap font-mono overflow-auto max-h-[600px] bg-muted p-4 rounded-md">
        {patch}
      </pre>
    </div>
  );
}

function TestsTab({ data }: { data?: Record<string, unknown> | null }) {
  if (!data) {
    return (
      <p className="text-muted-foreground">No test results available yet.</p>
    );
  }
  return (
    <pre className="text-sm whitespace-pre-wrap font-mono overflow-auto max-h-[600px]">
      {JSON.stringify(data, null, 2)}
    </pre>
  );
}

function ReviewTab({ data }: { data?: Record<string, unknown> | null }) {
  if (!data) {
    return (
      <p className="text-muted-foreground">No review results available yet.</p>
    );
  }

  const review = data as {
    summary?: string;
    findings?: { severity: string; category: string; description: string; file_path?: string; line_number?: number }[];
    satisfies_requirements?: boolean;
    test_coverage_adequate?: boolean;
    approval_recommendation?: string;
    risk_assessment?: string;
  };

  return (
    <div className="space-y-6 max-h-[600px] overflow-auto">
      {review.approval_recommendation && (
        <div className={`p-3 rounded-md text-sm font-medium ${
          review.approval_recommendation.toLowerCase().includes("approve")
            ? "bg-green-500/10 text-green-600"
            : "bg-yellow-500/10 text-yellow-600"
        }`}>
          Recommendation: {review.approval_recommendation}
        </div>
      )}

      {review.summary && (
        <section>
          <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-1">Summary</h3>
          <p className="text-sm">{review.summary}</p>
        </section>
      )}

      <div className="grid grid-cols-2 gap-4">
        <div className="flex items-center gap-2 text-sm">
          {review.satisfies_requirements ? (
            <CheckCircle2 className="h-4 w-4 text-green-500" />
          ) : (
            <XCircle className="h-4 w-4 text-red-500" />
          )}
          Requirements satisfied
        </div>
        <div className="flex items-center gap-2 text-sm">
          {review.test_coverage_adequate ? (
            <CheckCircle2 className="h-4 w-4 text-green-500" />
          ) : (
            <XCircle className="h-4 w-4 text-red-500" />
          )}
          Test coverage adequate
        </div>
      </div>

      {review.findings && review.findings.length > 0 && (
        <section>
          <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-2">Findings ({review.findings.length})</h3>
          <div className="space-y-2">
            {review.findings.map((f, i) => (
              <div key={i} className={`p-3 rounded-md border text-sm ${
                f.severity === "high" ? "border-red-500/30 bg-red-500/5" :
                f.severity === "medium" ? "border-yellow-500/30 bg-yellow-500/5" :
                "border-border bg-muted/50"
              }`}>
                <div className="flex items-center gap-2 mb-1">
                  <span className={`text-xs font-medium px-1.5 py-0.5 rounded uppercase ${
                    f.severity === "high" ? "bg-red-500/20 text-red-600" :
                    f.severity === "medium" ? "bg-yellow-500/20 text-yellow-600" :
                    "bg-muted text-muted-foreground"
                  }`}>{f.severity}</span>
                  <span className="text-xs text-muted-foreground">{f.category}</span>
                  {f.file_path && <code className="text-xs font-mono text-muted-foreground">{f.file_path}{f.line_number ? `:${f.line_number}` : ''}</code>}
                </div>
                <p>{f.description}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {review.risk_assessment && (
        <section>
          <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-1">Risk Assessment</h3>
          <p className="text-sm">{review.risk_assessment}</p>
        </section>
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
      icon = <CheckCircle2 className="h-4 w-4" />;
      label = "Completed";
      cls = "bg-green-500/10 text-green-600";
      break;
    case "failed":
      icon = <XCircle className="h-4 w-4" />;
      label = "Failed";
      cls = "bg-red-500/10 text-red-600";
      break;
    case "cancelled":
      icon = <XCircle className="h-4 w-4" />;
      label = "Cancelled";
      cls = "bg-muted text-muted-foreground";
      break;
    case "awaiting_plan_approval":
      icon = <AlertCircle className="h-4 w-4" />;
      label = "Plan Approval";
      cls = "bg-yellow-500/10 text-yellow-600";
      break;
    case "awaiting_publish_approval":
      icon = <AlertCircle className="h-4 w-4" />;
      label = "Publish Approval";
      cls = "bg-yellow-500/10 text-yellow-600";
      break;
    default:
      icon = <Clock className="h-4 w-4" />;
      label = status.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
      cls = "bg-blue-500/10 text-blue-600";
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium rounded-full ${cls}`}
    >
      {icon}
      {label}
    </span>
  );
}

function InfoItem({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="text-sm font-medium mt-0.5">{value}</p>
    </div>
  );
}
