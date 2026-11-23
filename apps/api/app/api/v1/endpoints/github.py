import hashlib
import hmac

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.schemas import RepositoryResponse
from app.auth.dependencies import get_current_user
from app.core.config import settings
from app.database.models import GitHubInstallation, Repository, RepositoryStatus, User
from app.database.session import get_db
from app.github.client import GitHubClient

router = APIRouter(prefix="/github", tags=["github"])


@router.post("/installations")
async def handle_installation(
    installation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(
        select(GitHubInstallation).where(
            GitHubInstallation.installation_id == installation_id
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Installation already registered")

    gh_client = GitHubClient(installation_id)

    installation = GitHubInstallation(
        installation_id=installation_id,
        user_id=current_user.id,
        account_login=current_user.username,
        account_type="User",
    )
    db.add(installation)
    await db.flush()

    repos = await gh_client.list_repositories()
    added = []
    for gh_repo in repos:
        repo = Repository(
            github_id=gh_repo["id"],
            installation_id=installation.id,
            full_name=gh_repo["full_name"],
            name=gh_repo["name"],
            owner=gh_repo["owner"]["login"],
            default_branch=gh_repo.get("default_branch", "main"),
            language=gh_repo.get("language"),
            description=gh_repo.get("description"),
            private=gh_repo.get("private", False),
            clone_url=gh_repo["clone_url"],
            status=RepositoryStatus.CONNECTED,
        )
        db.add(repo)
        added.append(gh_repo["full_name"])

    return {"installation_id": installation_id, "repositories_added": added}


@router.post("/sync-installations")
async def sync_installations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    installations = await GitHubClient.list_app_installations()

    added_repos: list[str] = []
    for inst in installations:
        inst_id = inst["id"]

        existing = await db.execute(
            select(GitHubInstallation).where(
                GitHubInstallation.installation_id == inst_id
            )
        )
        installation = existing.scalar_one_or_none()
        if not installation:
            installation = GitHubInstallation(
                installation_id=inst_id,
                user_id=current_user.id,
                account_login=inst["account"]["login"],
                account_type=inst["account"]["type"],
            )
            db.add(installation)
            await db.flush()

        gh_client = GitHubClient(inst_id)
        repos = await gh_client.list_repositories()
        for gh_repo in repos:
            repo_exists = await db.execute(
                select(Repository).where(Repository.github_id == gh_repo["id"])
            )
            if repo_exists.scalar_one_or_none():
                continue
            repo = Repository(
                github_id=gh_repo["id"],
                installation_id=installation.id,
                full_name=gh_repo["full_name"],
                name=gh_repo["name"],
                owner=gh_repo["owner"]["login"],
                default_branch=gh_repo.get("default_branch", "main"),
                language=gh_repo.get("language"),
                description=gh_repo.get("description"),
                private=gh_repo.get("private", False),
                clone_url=gh_repo["clone_url"],
                status=RepositoryStatus.CONNECTED,
            )
            db.add(repo)
            added_repos.append(gh_repo["full_name"])

    return {"installations_synced": len(installations), "repositories_added": added_repos}


@router.post("/webhooks")
async def github_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    body = await request.body()

    if settings.github_app_webhook_secret:
        signature = request.headers.get("X-Hub-Signature-256", "")
        expected = "sha256=" + hmac.new(
            settings.github_app_webhook_secret.encode(),
            body,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise HTTPException(status_code=401, detail="Invalid signature")

    event = request.headers.get("X-GitHub-Event", "")
    payload = await request.json()

    if event == "installation" and payload.get("action") == "created":
        pass  # handled via /installations endpoint

    if event == "issues":
        pass  # could auto-sync issues

    return {"status": "ok", "event": event}
