"""Throwaway git repositories for the tests."""

import subprocess
from pathlib import Path


class Repo:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Ada Author")
        self.git("config", "user.email", "ada@example.com")
        self.git("config", "core.autocrlf", "false")

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.path), *args],
            check=True, capture_output=True, encoding="utf-8",
        ).stdout.strip()

    def commit(self, message: str, files: dict[str, str] | None = None) -> str:
        files = files or {f"f{len(list(self.path.iterdir()))}.txt": message}
        for name, content in files.items():
            target = self.path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            self.git("add", name)
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def merge(self, branch: str, message: str, commits: list[str]) -> str:
        """Create a branch with the given commit messages and merge it with a merge commit."""
        self.git("switch", "-q", "-c", branch)
        for index, text in enumerate(commits):
            self.commit(text, {f"{branch}-{index}.txt": text})
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", message, branch)
        return self.git("rev-parse", "HEAD")
