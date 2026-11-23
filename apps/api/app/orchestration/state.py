from typing import Any, TypedDict


class CodePilotState(TypedDict, total=False):
    run_id: str
    repository_id: str
    issue_number: int

    repo_owner: str
    repo_name: str
    default_branch: str
    installation_id: int

    repo_tree: list[dict[str, Any]]
    file_contents: dict[str, str]

    repository_context: dict[str, Any]
    issue_analysis: dict[str, Any]
    implementation_plan: dict[str, Any]

    plan_approved: bool

    workspace_id: str
    branch_name: str
    generated_patch: str
    changed_files: list[str]

    test_results: dict[str, Any]
    review_results: dict[str, Any]

    publish_approved: bool
    pull_request_url: str
    pull_request_number: int

    retry_count: int
    max_retries: int
    errors: list[str]

    current_stage: str
    total_tokens: int
    estimated_cost: float
