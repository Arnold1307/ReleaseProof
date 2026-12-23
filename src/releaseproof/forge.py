"""Human approvals from GitHub or GitLab.

An approval counts if the change request was merged and somebody other than its author,
who is not a bot, approved it and did not take that back.
"""

import functools
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from releaseproof.requirements import Approval

__all__ = ["Approval", "ForgeError", "GitHub", "GitLab", "from_remote"]

_REMOTE = re.compile(r"^(?:https?://(?:[^@/]+@)?|ssh://(?:[^@/]+@)?|[^@/\s]+@)"
                     r"(github|gitlab)\.com[:/](.+?)(?:\.git)?/?$")


def from_remote(url: str) -> tuple[str, str] | None:
    """Forge and project of a remote URL; None for self-hosted forges, where guessing would be wrong."""
    match = _REMOTE.match(url)
    return (match.group(1), match.group(2)) if match else None


class ForgeError(RuntimeError):
    """The forge could not be asked. Never to be read as 'not approved'."""


def _http(url: str, headers: dict):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
            return json.load(response)
    except urllib.error.URLError as error:
        raise ForgeError(f"{url}: {error}") from error


def _paged(fetch, url: str, headers: dict) -> list:
    items, page = [], 1
    while True:
        batch = fetch(f"{url}?per_page=100&page={page}", headers)
        items += batch
        if len(batch) < 100:
            return items
        page += 1


class GitHub:
    def __init__(self, repository: str, token: str, api: str = "https://api.github.com", fetch=_http):
        self.base = f"{api}/repos/{repository}"
        self.headers = {"Accept": "application/vnd.github+json", "User-Agent": "ReleaseProof",
                        "Authorization": f"Bearer {token}"}
        self.fetch = fetch
        self._pulls = functools.cache(lambda sha: _paged(fetch, f"{self.base}/commits/{sha}/pulls", self.headers))

    def request_text(self, sha: str) -> str:
        """Title and description of the pull request that produced exactly this commit.

        A later release pull request contains the commit too, but its description covers other changes.
        """
        return "\n".join(f"{pull['title']}\n{pull.get('body') or ''}" for pull in self._pulls(sha)
                         if pull.get("merged_at") and pull.get("merge_commit_sha") == sha)

    def approval(self, sha: str) -> Approval | None:
        for pull in self._pulls(sha):
            if not pull.get("merged_at"):
                continue
            author = (pull.get("user") or {}).get("login")
            latest: dict[str, dict] = {}
            for review in _paged(self.fetch, f"{self.base}/pulls/{pull['number']}/reviews", self.headers):
                user = review.get("user") or {}
                if user.get("type") != "Bot" and user.get("login") != author and review["state"] not in ("COMMENTED", "PENDING"):
                    latest[user.get("login")] = review
            for login, review in latest.items():
                # An approval of an earlier push says nothing about what was merged.
                if review["state"] == "APPROVED" and review["commit_id"] == pull["head"]["sha"]:
                    return Approval(login, review["submitted_at"])
        return None


class GitLab:
    def __init__(self, project: str, token: str, api: str = "https://gitlab.com/api/v4", fetch=_http):
        self.base = f"{api}/projects/{urllib.parse.quote(project, safe='')}"
        self.headers = {"PRIVATE-TOKEN": token, "User-Agent": "ReleaseProof"}
        self.fetch = fetch
        self._requests = functools.cache(
            lambda sha: _paged(fetch, f"{self.base}/repository/commits/{sha}/merge_requests", self.headers))

    def request_text(self, sha: str) -> str:
        """Title and description of the merge request that produced exactly this commit."""
        return "\n".join(f"{request['title']}\n{request.get('description') or ''}" for request in self._requests(sha)
                         if request.get("state") == "merged"
                         and sha in (request.get("merge_commit_sha"), request.get("squash_commit_sha"), request.get("sha")))

    def approval(self, sha: str) -> Approval | None:
        for request in self._requests(sha):
            if request.get("state") != "merged":
                continue
            author = (request.get("author") or {}).get("username")
            data = self.fetch(f"{self.base}/merge_requests/{request['iid']}/approvals", self.headers)
            for entry in data.get("approved_by", []):
                user = entry["user"]["username"]
                bot = user.startswith(("project_", "group_")) and "_bot" in user
                if user != author and not bot and entry.get("approved_at"):
                    return Approval(user, entry["approved_at"])
        return None
