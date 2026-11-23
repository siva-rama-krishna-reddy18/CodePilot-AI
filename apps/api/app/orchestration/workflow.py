import structlog
from langgraph.graph import END, StateGraph

from app.agents.code_engineer import generate_code_changes
from app.agents.issue_planner import create_implementation_plan
from app.agents.repository_analyst import analyze_repository
from app.agents.review_agent import review_changes
from app.agents.schemas import ImplementationPlan, RepositoryContext
from app.github.client import GitHubClient
from app.orchestration.state import CodePilotState
from app.llm.anthropic_provider import AnthropicProvider

logger = structlog.get_logger()


async def load_repository(state: CodePilotState) -> dict:
    logger.info("workflow.load_repository", run_id=state["run_id"])
    gh = GitHubClient(state["installation_id"])

    tree = await gh.get_repo_tree(
        state["repo_owner"], state["repo_name"], state["default_branch"]
    )

    return {
        "repo_tree": tree,
        "current_stage": "repository_loaded",
    }


async def analyze_issue(state: CodePilotState) -> dict:
    logger.info("workflow.analyze_issue", run_id=state["run_id"])
    llm = AnthropicProvider()

    issue_title = state.get("issue_analysis", {}).get("title", f"Issue #{state['issue_number']}")
    issue_body = state.get("issue_analysis", {}).get("body", "")

    repo_context = await analyze_repository(
        llm=llm,
        repo_structure=state.get("repo_tree", []),
        issue_title=issue_title,
        issue_body=issue_body,
    )

    return {
        "repository_context": repo_context.model_dump(),
        "current_stage": "issue_analyzed",
    }


async def generate_plan(state: CodePilotState) -> dict:
    logger.info("workflow.generate_plan", run_id=state["run_id"])
    llm = AnthropicProvider()

    issue_data = state.get("issue_analysis", {})
    repo_context = RepositoryContext(**state["repository_context"])

    plan = await create_implementation_plan(
        llm=llm,
        issue_title=issue_data.get("title", ""),
        issue_body=issue_data.get("body", ""),
        repo_context=repo_context,
    )

    return {
        "implementation_plan": plan.model_dump(),
        "current_stage": "plan_generated",
    }


def check_plan_approval(state: CodePilotState) -> str:
    if state.get("plan_approved"):
        return "approved"
    return "awaiting_approval"


async def create_workspace(state: CodePilotState) -> dict:
    logger.info("workflow.create_workspace", run_id=state["run_id"])

    branch_name = f"codepilot/issue-{state['issue_number']}"

    return {
        "workspace_id": f"ws-{state['run_id'][:8]}",
        "branch_name": branch_name,
        "current_stage": "workspace_created",
    }


async def generate_patch(state: CodePilotState) -> dict:
    logger.info("workflow.generate_patch", run_id=state["run_id"])
    llm = AnthropicProvider()

    plan = ImplementationPlan(**state["implementation_plan"])

    gh = GitHubClient(state["installation_id"])
    file_contents: dict[str, str] = {}
    for f in plan.relevant_files[:10]:
        try:
            content = await gh.get_file_content(
                state["repo_owner"], state["repo_name"], f.path
            )
            file_contents[f.path] = content
        except Exception:
            logger.warning("workflow.file_read_failed", path=f.path)

    result = await generate_code_changes(
        llm=llm,
        plan=plan,
        file_contents=file_contents,
    )

    return {
        "generated_patch": result.patch,
        "changed_files": [f.file_path for f in result.changed_files],
        "current_stage": "patch_generated",
    }


async def run_tests(state: CodePilotState) -> dict:
    logger.info("workflow.run_tests", run_id=state["run_id"])

    # TODO: Execute tests in Docker sandbox
    test_results = {
        "passed": 0,
        "failed": 0,
        "errors": 0,
        "test_output": "Test execution not yet implemented",
        "duration_ms": 0,
        "failures": [],
    }

    return {
        "test_results": test_results,
        "current_stage": "tests_completed",
    }


def check_tests(state: CodePilotState) -> str:
    results = state.get("test_results", {})
    if results.get("failed", 0) == 0 and results.get("errors", 0) == 0:
        return "passed"

    retry_count = state.get("retry_count", 0)
    max_retries = state.get("max_retries", 3)
    if retry_count < max_retries:
        return "retry"
    return "failed"


async def review_diff(state: CodePilotState) -> dict:
    logger.info("workflow.review_diff", run_id=state["run_id"])
    llm = AnthropicProvider()

    plan = ImplementationPlan(**state["implementation_plan"])

    review = await review_changes(
        llm=llm,
        plan=plan,
        patch=state.get("generated_patch", ""),
        test_results=state.get("test_results"),
    )

    return {
        "review_results": review.model_dump(),
        "current_stage": "review_completed",
    }


def check_publish_approval(state: CodePilotState) -> str:
    if state.get("publish_approved"):
        return "approved"
    return "awaiting_approval"


async def push_and_create_pr(state: CodePilotState) -> dict:
    logger.info("workflow.push_and_create_pr", run_id=state["run_id"])

    gh = GitHubClient(state["installation_id"])

    # TODO: Push branch with committed changes

    plan = state.get("implementation_plan", {})
    pr = await gh.create_pull_request(
        owner=state["repo_owner"],
        repo=state["repo_name"],
        title=f"[CodePilot] {plan.get('problem_summary', f'Fix issue #{state["issue_number"]}')}",
        body=f"## Summary\n{plan.get('problem_summary', '')}\n\n"
        f"## Changes\n{chr(10).join(f'- {f}' for f in state.get('changed_files', []))}\n\n"
        f"*Generated by CodePilot AI*",
        head=state["branch_name"],
        base=state["default_branch"],
    )

    return {
        "pull_request_url": pr["html_url"],
        "pull_request_number": pr["number"],
        "current_stage": "completed",
    }


def build_workflow() -> StateGraph:
    workflow = StateGraph(CodePilotState)

    workflow.add_node("load_repository", load_repository)
    workflow.add_node("analyze_issue", analyze_issue)
    workflow.add_node("generate_plan", generate_plan)
    workflow.add_node("create_workspace", create_workspace)
    workflow.add_node("generate_patch", generate_patch)
    workflow.add_node("run_tests", run_tests)
    workflow.add_node("review_diff", review_diff)
    workflow.add_node("push_and_create_pr", push_and_create_pr)

    workflow.set_entry_point("load_repository")
    workflow.add_edge("load_repository", "analyze_issue")
    workflow.add_edge("analyze_issue", "generate_plan")

    workflow.add_conditional_edges(
        "generate_plan",
        check_plan_approval,
        {"approved": "create_workspace", "awaiting_approval": END},
    )

    workflow.add_edge("create_workspace", "generate_patch")
    workflow.add_edge("generate_patch", "run_tests")

    workflow.add_conditional_edges(
        "run_tests",
        check_tests,
        {"passed": "review_diff", "retry": "generate_patch", "failed": END},
    )

    workflow.add_conditional_edges(
        "review_diff",
        check_publish_approval,
        {"approved": "push_and_create_pr", "awaiting_approval": END},
    )

    workflow.add_edge("push_and_create_pr", END)

    return workflow
