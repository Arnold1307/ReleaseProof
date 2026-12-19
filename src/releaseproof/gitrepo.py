"""The only module that runs git."""

import subprocess
from dataclasses import dataclass
from pathlib import Path


class GitError(RuntimeError):
    pass


@dataclass
class Change:
    """One step on the first-parent line: a merge with its branch, or a direct commit."""

    sha: str
    parents: list[str]
    author: str
    author_email: str
    committed_at: str
    subject: str
    commits: list[str]
    text: str  # all commit messages that belong to this change


class Git:
    def __init__(self, path: Path | str):
        self.path = Path(path)

    def run(self, *args: str, ok_codes: tuple[int, ...] = (0,)) -> str:
        result = subprocess.run(
            ["git", "-C", str(self.path), "-c", "core.quotepath=off", *args],
            capture_output=True, encoding="utf-8", errors="replace",
        )
        if result.returncode not in ok_codes:
            raise GitError(f"git {args[0]}: {result.stderr.strip()}")
        return result.stdout

    def resolve(self, rev: str) -> str:
        return self.run("rev-parse", "--verify", "--end-of-options", f"{rev}^{{commit}}").strip()

    def committed_at(self, rev: str) -> str:
        return self.run("log", "-1", "--format=%cI", self.resolve(rev), "--").strip()

    def worktrees(self) -> list[str]:
        out = self.run("worktree", "list", "--porcelain")
        return [line[len("worktree "):] for line in out.splitlines() if line.startswith("worktree ")]

    def files_at(self, rev: str) -> list[str]:
        return self.run("ls-tree", "-r", "--name-only", "-z", rev).split("\0")[:-1]

    def show(self, rev: str, path: str) -> str:
        return self.run("show", f"{rev}:{path}")

    def files_mentioning(self, rev: str, token: str) -> list[str]:
        out = self.run("grep", "-l", "-z", "-F", "-w", "-e", token, rev, ok_codes=(0, 1))
        return [entry.split(":", 1)[1] for entry in out.split("\0") if entry]

    def note(self, ref: str, sha: str) -> str | None:
        result = subprocess.run(
            ["git", "-C", str(self.path), "notes", f"--ref={ref}", "show", sha],
            capture_output=True, encoding="utf-8", errors="replace",
        )
        return result.stdout if result.returncode == 0 else None

    def changes(self, start: str | None, end: str, since: str | None = None) -> list[Change]:
        """First-parent changes after ``start`` up to ``end``, oldest first."""
        span = f"{self.resolve(start)}..{self.resolve(end)}" if start else self.resolve(end)
        limit = [f"--since={since}"] if since else []
        out = self.run("log", "--first-parent", "--reverse", *limit,
                       "--format=%H%x00%P%x00%an%x00%ae%x00%cI%x00%s%x00%B%x01", span, "--")
        changes = []
        for record in out.split("\x01"):
            record = record.lstrip("\n")
            if not record:
                continue
            sha, parents, author, email, at, subject, body = record.split("\0", 6)
            parents = parents.split()
            commits, text = [sha], body
            if len(parents) > 1:
                commits = self.run("rev-list", "--reverse", f"{parents[0]}..{sha}", "--").split()
                text = self.run("log", "--format=%B", f"{parents[0]}..{sha}", "--")
            changes.append(Change(sha, parents, author, email, at, subject, commits, text))
        return changes
