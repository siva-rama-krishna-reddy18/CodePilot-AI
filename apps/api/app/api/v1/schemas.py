import uuid
from datetime import datetime

from pydantic import BaseModel


class UserResponse(BaseModel):
    id: uuid.UUID
    github_id: int
    username: str
    email: str | None
    avatar_url: str | None

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class RepositoryResponse(BaseModel):
    id: uuid.UUID
    github_id: int
    full_name: str
    name: str
    owner: str
    default_branch: str
    language: str | None
    description: str | None
    private: bool
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class IssueResponse(BaseModel):
    id: uuid.UUID
    repository_id: uuid.UUID
    github_issue_number: int
    title: str
    body: str | None
    state: str
    labels: list | None
    author: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CreateRunRequest(BaseModel):
    repository_id: uuid.UUID
    issue_number: int


class RunResponse(BaseModel):
    id: uuid.UUID
    repository_id: uuid.UUID
    issue_number: int
    status: str
    current_stage: str | None
    implementation_plan: dict | None
    changed_files: list | None
    test_results: dict | None
    review_results: dict | None
    pull_request_url: str | None
    model_provider: str
    model_name: str
    total_tokens: int
    estimated_cost: float | None
    retry_count: int
    errors: list | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class RunListResponse(BaseModel):
    runs: list[RunResponse]
    total: int


class ApprovalRequest(BaseModel):
    decision: str
    reason: str | None = None


class ApprovalResponse(BaseModel):
    id: uuid.UUID
    run_id: uuid.UUID
    approval_type: str
    decision: str
    reason: str | None
    decided_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class RunEventResponse(BaseModel):
    event_type: str
    data: dict
    timestamp: datetime


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str
