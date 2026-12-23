"""The only module that runs git."""

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


_UPDATE_BOT = re.compile(r"^(dependabot|renovate)(\[bot\]|-bot| bot)?$", re.IGNORECASE)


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
    messages: dict[str, str] = field(default_factory=dict)  # the same messages by commit
    update_bot: bool = False  # by author name, which anyone can set: for display, never for a decision


class Git:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self._noted: dict[str, set[str]] = {}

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

    def remote(self) -> str | None:
        try:
            return self.run("remote", "get-url", "origin").strip()
        except GitError:
            return None

    def require_full_history(self) -> None:
        """A shallow clone hides changes and blames the wrong one. That must not look like an answer."""
        if self.run("rev-parse", "--is-shallow-repository").strip() == "true":
            raise GitError("Historie unvollständig (shallow clone); mit 'git fetch --unshallow' "
                           "bzw. fetch-depth: 0 vollständig holen")

    def has_path(self, rev: str, path: str) -> bool:
        return bool(self.run("ls-tree", "--name-only", rev, "--", path).strip())

    def files_at(self, rev: str) -> list[str]:
        return self.run("ls-tree", "-r", "--name-only", "-z", rev).split("\0")[:-1]

    def show(self, rev: str, path: str) -> str:
        return self.run("show", f"{rev}:{path}")

    def files_mentioning(self, rev: str, token: str) -> list[str]:
        out = self.run("grep", "-l", "-z", "-F", "-w", "-e", token, rev, ok_codes=(0, 1))
        return [entry.split(":", 1)[1] for entry in out.split("\0") if entry]

    def note(self, ref: str, sha: str) -> str | None:
        if ref not in self._noted:
            listed = self.run("notes", f"--ref={ref}", "list")
            self._noted[ref] = {line.split()[1] for line in listed.splitlines()}
        if sha not in self._noted[ref]:
            return None
        result = subprocess.run(
            ["git", "-C", str(self.path), "notes", f"--ref={ref}", "show", sha],
            capture_output=True, encoding="utf-8", errors="replace",
        )
        return result.stdout if result.returncode == 0 else None

    def _branch(self, span: str) -> tuple[dict[str, str], bool]:
        """Messages by commit, and whether an update bot wrote every commit that is not a merge."""
        out = self.run("log", "--format=%H%x00%P%x00%an%x00%B%x01", span, "--")
        records = [r.lstrip("\n").split("\0", 3) for r in out.split("\x01") if r.strip()]
        writers = [author for _, parents, author, _ in records if len(parents.split()) < 2]
        return ({sha: body for sha, _, _, body in records},
                bool(writers) and all(_UPDATE_BOT.match(writer) for writer in writers))

    def changes(self, start: str | None, end: str, since: str | None = None, path: str | None = None,
                limit: int | None = None) -> list[Change]:
        """First-parent changes after ``start`` up to ``end``, oldest first.

        With ``path`` only changes that touched it, with ``limit`` only the newest ones.
        """
        span = f"{self.resolve(start)}..{self.resolve(end)}" if start else self.resolve(end)
        options = [f"--since={since}"] if since else []
        if limit:
            options.append(f"--max-count={limit}")
        where = [f":(literal){path}"] if path else []
        out = self.run("log", "--first-parent", "--reverse", *options,
                       "--format=%H%x00%P%x00%an%x00%ae%x00%cI%x00%s%x00%B%x01", span, "--", *where)
        changes = []
        for record in out.split("\x01"):
            record = record.lstrip("\n")
            if not record:
                continue
            sha, parents, author, email, at, subject, body = record.split("\0", 6)
            parents = parents.split()
            messages, bot = {sha: body}, bool(_UPDATE_BOT.match(author))
            if len(parents) > 1:
                messages, bot = self._branch(f"{parents[0]}..{sha}")
            changes.append(Change(sha, parents, author, email, at, subject, list(reversed(messages)),
                                  "\n".join(messages.values()), messages, bot))
        return changes
