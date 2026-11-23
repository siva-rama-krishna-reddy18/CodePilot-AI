import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.schemas import IssueResponse, RepositoryResponse
from app.auth.dependencies import get_current_user
from app.database.models import GitHubInstallation, Issue, Repository, User
from app.database.session import get_db
from app.github.client import GitHubClient

router = APIRouter(prefix="/repositories", tags=["repositories"])


@router.get("", response_model=list[RepositoryResponse])
async def list_repositories(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Repository)
        .join(GitHubInstallation)
        .where(GitHubInstallation.user_id == current_user.id)
        .order_by(Repository.full_name)
    )
    repos = result.scalars().all()
    return [RepositoryResponse.model_validate(r) for r in repos]


@router.get("/{repo_id}", response_model=RepositoryResponse)
async def get_repository(
    repo_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Repository)
        .join(GitHubInstallation)
        .where(Repository.id == repo_id, GitHubInstallation.user_id == current_user.id)
    )
    repo = result.scalar_one_or_none()
    if repo is None:
        raise HTTPException(status_code=404, detail="Repository not found")
    return RepositoryResponse.model_validate(repo)


@router.post("/{repo_id}/sync-issues")
async def sync_issues(
    repo_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Repository)
        .join(GitHubInstallation)
        .where(Repository.id == repo_id, GitHubInstallation.user_id == current_user.id)
    )
    repo = result.scalar_one_or_none()
    if repo is None:
        raise HTTPException(status_code=404, detail="Repository not found")

    install_result = await db.execute(
        select(GitHubInstallation).where(GitHubInstallation.id == repo.installation_id)
    )
    installation = install_result.scalar_one()

    gh_client = GitHubClient(installation.installation_id)
    gh_issues = await gh_client.list_issues(repo.owner, repo.name)

    synced = 0
    for gh_issue in gh_issues:
        existing = await db.execute(
            select(Issue).where(
                Issue.repository_id == repo.id,
                Issue.github_issue_number == gh_issue["number"],
            )
        )
        issue = existing.scalar_one_or_none()

        if issue is None:
            issue = Issue(
                repository_id=repo.id,
                github_issue_number=gh_issue["number"],
                title=gh_issue["title"],
                body=gh_issue.get("body"),
                state=gh_issue["state"],
                labels=[label["name"] for label in gh_issue.get("labels", [])],
                author=gh_issue.get("user", {}).get("login"),
            )
            db.add(issue)
        else:
            issue.title = gh_issue["title"]
            issue.body = gh_issue.get("body")
            issue.state = gh_issue["state"]
            issue.labels = [label["name"] for label in gh_issue.get("labels", [])]

        synced += 1

    return {"synced": synced}


@router.get("/{repo_id}/issues", response_model=list[IssueResponse])
async def list_issues(
    repo_id: uuid.UUID,
    state: str = "open",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo_result = await db.execute(
        select(Repository)
        .join(GitHubInstallation)
        .where(Repository.id == repo_id, GitHubInstallation.user_id == current_user.id)
    )
    if repo_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Repository not found")

    result = await db.execute(
        select(Issue)
        .where(Issue.repository_id == repo_id, Issue.state == state)
        .order_by(Issue.github_issue_number.desc())
    )
    issues = result.scalars().all()
    return [IssueResponse.model_validate(i) for i in issues]
