"""Which AI took part? Reads what other tools already record. Silence means unknown."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from releaseproof.gitrepo import Change, Git


@dataclass(frozen=True)
class Provenance:
    source: str  # git-ai | agent-trace | trailer
    tool: str
    model: str
    commit: str


_AI_ADDRESS = re.compile(
    r"@(?:anthropic\.com|openai\.com|cursor\.com|cursor\.sh|devin\.ai|aider\.chat)>"
    r"|copilot", re.IGNORECASE)
_AI_NAME = re.compile(r"^(Claude|GitHub Copilot|Copilot|Cursor|Codex|Gemini|aider|Devin|ChatGPT)\b", re.IGNORECASE)
_DEPENDENCY_BOTS = re.compile(r"dependabot|renovate|github-actions", re.IGNORECASE)


def load_traces(path: Path) -> dict[str, list[Provenance]]:
    """Agent Trace records (JSON lines or a single JSON file), keyed by git revision."""
    path = Path(path)
    files = sorted(path.glob("*.json*")) if path.is_dir() else [path]
    found: dict[str, list[Provenance]] = {}
    for file in files:
        text = file.read_text(encoding="utf-8-sig")
        if file.suffix == ".jsonl":
            records = [json.loads(line) for line in text.splitlines() if line.strip()]
        else:
            data = json.loads(text)
            records = data if isinstance(data, list) else [data]
        for record in records:
            revision = record.get("vcs", {}).get("revision")
            if not revision:
                continue
            tool = record.get("tool", {}).get("name", "unbekannt")
            for entry in record.get("files", []):
                for conversation in entry.get("conversations", []):
                    who = conversation.get("contributor", {})
                    if who.get("type") in ("ai", "mixed"):
                        found.setdefault(revision, []).append(
                            Provenance("agent-trace", tool, who.get("model_id", "unbekannt"), revision))
    return found


def _from_note(note: str, sha: str) -> list[Provenance]:
    _, separator, metadata = note.partition("\n---\n")
    if not separator:
        return []
    try:
        data = json.loads(metadata)
    except json.JSONDecodeError:
        return []
    found = []
    for entry in [*data.get("sessions", {}).values(), *data.get("prompts", {}).values()]:
        agent = entry.get("agent_id", {})
        found.append(Provenance("git-ai", agent.get("tool", "unbekannt"), agent.get("model", "unbekannt"), sha))
    return found


def _from_trailers(message: str, sha: str) -> list[Provenance]:
    found = []
    for name, address in re.findall(r"^(?:Co-Authored-By|Assisted-by):\s*([^<\n]+?)\s*(<[^>\n]*>)?\s*$",
                                    message, re.MULTILINE | re.IGNORECASE):
        if _DEPENDENCY_BOTS.search(name):
            continue
        known = _AI_NAME.match(name)
        if _AI_ADDRESS.search(address) or (known and not address):
            found.append(Provenance("trailer", known.group(1) if known else name, name, sha))
    return found


def detect(git: Git, change: Change, traces: dict | None = None) -> list[Provenance]:
    found: list[Provenance] = []
    for sha in change.commits:
        note = git.note("ai", sha)
        if note:
            found += _from_note(note, sha)
        found += (traces or {}).get(sha, [])
        found += _from_trailers(git.run("log", "-1", "--format=%B", sha), sha)
    return list(dict.fromkeys(found))
