import time
from pathlib import Path
from typing import Any

import httpx
import jwt

from app.core.config import settings

GITHUB_API_BASE = "https://api.github.com"


class GitHubClient:
    def __init__(self, installation_id: int):
        self.installation_id = installation_id
        self._token: str | None = None
        self._token_expires_at: float = 0

    def _create_jwt(self) -> str:
        now = int(time.time())
        payload = {
            "iat": now - 60,
            "exp": now + (10 * 60),
            "iss": settings.github_app_id,
        }
        if settings.github_app_private_key:
            private_key = settings.github_app_private_key.replace("\\n", "\n")
        else:
            private_key = Path(settings.github_app_private_key_path).read_text()
        return jwt.encode(payload, private_key, algorithm="RS256")

    async def _get_installation_token(self) -> str:
        if self._token and time.time() < self._token_expires_at:
            return self._token

        jwt_token = self._create_jwt()
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{GITHUB_API_BASE}/app/installations/{self.installation_id}/access_tokens",
                headers={
                    "Authorization": f"Bearer {jwt_token}",
                    "Accept": "application/vnd.github+json",
                },
            )
            response.raise_for_status()
            data = response.json()
            self._token = data["token"]
            self._token_expires_at = time.time() + 3500
            return self._token  # type: ignore[return-value]

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        token = await self._get_installation_token()
        async with httpx.AsyncClient() as client:
            response = await client.request(
                method,
                f"{GITHUB_API_BASE}{path}",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github+json",
                },
                **kwargs,
            )
            response.raise_for_status()
            return response.json()

    @staticmethod
    async def list_app_installations() -> list[dict[str, Any]]:
        now = int(time.time())
        payload = {
            "iat": now - 60,
            "exp": now + (10 * 60),
            "iss": settings.github_app_id,
        }
        if settings.github_app_private_key:
            private_key = settings.github_app_private_key.replace("\\n", "\n")
        else:
            private_key = Path(settings.github_app_private_key_path).read_text()
        jwt_token = jwt.encode(payload, private_key, algorithm="RS256")

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{GITHUB_API_BASE}/app/installations",
                headers={
                    "Authorization": f"Bearer {jwt_token}",
                    "Accept": "application/vnd.github+json",
                },
            )
            response.raise_for_status()
            return response.json()

    async def get_repository(self, owner: str, repo: str) -> dict[str, Any]:
        return await self._request("GET", f"/repos/{owner}/{repo}")

    async def list_repositories(self) -> list[dict[str, Any]]:
        data = await self._request("GET", "/installation/repositories")
        return data.get("repositories", [])

    async def list_issues(
        self, owner: str, repo: str, state: str = "open"
    ) -> list[dict[str, Any]]:
        return await self._request(
            "GET",
            f"/repos/{owner}/{repo}/issues",
            params={"state": state, "per_page": 100},
        )

    async def get_issue(self, owner: str, repo: str, issue_number: int) -> dict[str, Any]:
        return await self._request("GET", f"/repos/{owner}/{repo}/issues/{issue_number}")

    async def create_branch(
        self, owner: str, repo: str, branch_name: str, sha: str
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/repos/{owner}/{repo}/git/refs",
            json={"ref": f"refs/heads/{branch_name}", "sha": sha},
        )

    async def get_default_branch_sha(self, owner: str, repo: str, branch: str) -> str:
        data = await self._request("GET", f"/repos/{owner}/{repo}/git/ref/heads/{branch}")
        return data["object"]["sha"]

    async def create_pull_request(
        self,
        owner: str,
        repo: str,
        title: str,
        body: str,
        head: str,
        base: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/repos/{owner}/{repo}/pulls",
            json={"title": title, "body": body, "head": head, "base": base},
        )

    async def get_repo_tree(
        self, owner: str, repo: str, sha: str = "HEAD"
    ) -> list[dict[str, Any]]:
        data = await self._request(
            "GET",
            f"/repos/{owner}/{repo}/git/trees/{sha}",
            params={"recursive": "1"},
        )
        return data.get("tree", [])

    async def get_file_content(
        self, owner: str, repo: str, path: str, ref: str | None = None
    ) -> str:
        import base64

        params = {}
        if ref:
            params["ref"] = ref
        data = await self._request(
            "GET", f"/repos/{owner}/{repo}/contents/{path}", params=params
        )
        return base64.b64decode(data["content"]).decode("utf-8")
