from __future__ import annotations

import base64
import os
import re
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

from git import Repo
from github import Auth, Github


@dataclass
class GitHubRepositoryInfo:
    github_id: int
    full_name: str
    clone_url: str
    default_branch: str
    description: str | None
    language: str | None
    stars: int
    forks: int
    metadata: dict[str, Any]


def _sanitize_remote_url(url: str) -> str:
    """Strip any embedded user:pass@ or token@ credentials from an HTTPS remote URL."""
    return re.sub(r"^(https?://)[^/@\s]+@", r"\1", url or "")


@contextmanager
def _git_auth_env(token: str | None) -> Iterator[dict[str, str]]:
    """Provide ephemeral git HTTP bearer/basic header via environment without writing .git/config."""
    if not token:
        yield {}
        return
    basic = base64.b64encode(f"x-access-token:{token}".encode("utf-8")).decode("ascii")
    env = {
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "http.extraHeader",
        "GIT_CONFIG_VALUE_0": f"Authorization: Basic {basic}",
    }
    yield env


class GitHubClient:
    """Thin wrapper around PyGithub and GitPython for repository sync operations."""

    def __init__(self, token: str) -> None:
        self.token = token
        self._client = Github(auth=Auth.Token(token)) if token else Github()

    def get_user_login(self) -> str:
        return self._client.get_user().login

    def list_repositories(self) -> list[GitHubRepositoryInfo]:
        repositories: list[GitHubRepositoryInfo] = []
        for repo in self._client.get_user().get_repos():
            repositories.append(
                GitHubRepositoryInfo(
                    github_id=repo.id,
                    full_name=repo.full_name,
                    clone_url=_sanitize_remote_url(repo.clone_url),
                    default_branch=repo.default_branch or "main",
                    description=repo.description,
                    language=repo.language,
                    stars=repo.stargazers_count,
                    forks=repo.forks_count,
                    metadata={
                        "private": repo.private,
                        "archived": repo.archived,
                        "updated_at": repo.updated_at.isoformat() if repo.updated_at else None,
                    },
                )
            )
        return repositories

    def clone_or_pull(self, clone_url: str, local_path: Path, token: str | None = None) -> str:
        local_path.parent.mkdir(parents=True, exist_ok=True)
        clean_url = _sanitize_remote_url(clone_url)
        effective_token = token or self.token

        if local_path.exists() and (local_path / ".git").exists():
            repo = Repo(local_path)
            if "origin" in [r.name for r in repo.remotes]:
                current_url = next(repo.remotes.origin.urls, "")
                sanitized_current = _sanitize_remote_url(current_url)
                if sanitized_current != current_url:
                    repo.remotes.origin.set_url(sanitized_current)
            with _git_auth_env(effective_token) as env:
                with repo.git.custom_environment(**env):
                    repo.remotes.origin.pull()
            return str(local_path)

        with _git_auth_env(effective_token) as env:
            Repo.clone_from(clean_url, local_path, env={**os.environ, **env} if env else None)
        return str(local_path)
