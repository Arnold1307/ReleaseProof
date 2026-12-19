"""Import requirements from the formats teams already use."""

import csv
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from releaseproof.gitrepo import Git


@dataclass
class Criterion:
    id: str  # AK-n, as sdlc-evidence/v1 demands
    text: str
    origin: str = ""  # the id the source document uses


@dataclass
class Approval:
    by: str
    at: str


@dataclass
class Requirement:
    ref: str
    version: int
    checksum: str
    title: str
    criteria: list[Criterion]
    source: str
    approvals: list[Approval] = field(default_factory=list)


def _digest(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def _numbered(items: list[tuple[str, str]]) -> list[Criterion]:
    return [Criterion(f"AK-{n}", text.strip(), origin) for n, (origin, text) in enumerate(items, 1)]


def _title(text: str, fallback: str) -> str:
    match = re.search(r"^# +(.+)$", text, re.MULTILINE)
    return match.group(1).strip() if match else fallback


def _factory_spec(text: str, path: str) -> Requirement | None:
    front = re.match(r"\A﻿?---\n(.*?)\n---\n", text, re.DOTALL)
    if not front or "factory-spec/v1" not in front.group(1):
        return None
    meta = {}
    for line in front.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip("'\"")
    criteria = []
    for block in re.finditer(r"^### (AK-\d+)\n(.*?)(?=^##|\Z)", text, re.MULTILINE | re.DOTALL):
        parts = re.findall(r"^- \*\*(?:Gegeben|Wenn|Dann)\*\* (.+)$", block.group(2), re.MULTILINE)
        criteria.append(Criterion(block.group(1), " / ".join(parts) or block.group(1), block.group(1)))
    return Requirement(meta["ref"], int(meta["version"]), meta["checksum"], meta.get("title", meta["ref"]),
                       criteria, path)


def _spec_kit(text: str) -> list[tuple[str, str]]:
    return re.findall(r"^\s*-\s*\*\*(FR-\d+)\*\*:?\s*(.+)$", text, re.MULTILINE)


def _openspec(text: str) -> list[tuple[str, str]]:
    return [(name.strip(), name) for name in re.findall(r"^### Requirement:\s*(.+)$", text, re.MULTILINE)]


def _kiro(text: str) -> list[tuple[str, str]]:
    blocks = re.findall(r"^### Requirement (\d+)[^\n]*\n(.*?)(?=^##|\Z)", text, re.MULTILINE | re.DOTALL)
    return [(f"Requirement {n}", " ".join(body.split())[:500] or f"Requirement {n}") for n, body in blocks]


_LAYOUTS = (
    (re.compile(r"(?:^|/)\.kiro/specs/([^/]+)/requirements\.md$"), _kiro),
    (re.compile(r"(?:^|/)openspec/specs/([^/]+)/spec\.md$"), _openspec),
    (re.compile(r"(?:^|/)specs/(\d{3}-[^/]+)/spec\.md$"), _spec_kit),
)


def load(git: Git, rev: str) -> list[Requirement]:
    """Requirements as they exist in ``rev``, never from the working tree."""
    found = []
    for path in git.files_at(rev):
        if not path.endswith(".md"):
            continue
        for pattern, parse in _LAYOUTS:
            match = pattern.search(path)
            if match:
                text = git.show(rev, path)
                criteria = _numbered(parse(text))
                if criteria:
                    ref = match.group(1)
                    found.append(Requirement(ref, 1, _digest(text), _title(text, ref), criteria, path))
                break
        else:
            if re.search(r"(?:^|/)(specs?|docs)/", path):
                spec = _factory_spec(git.show(rev, path), path)
                if spec:
                    found.append(spec)
    return found


def load_jira(export: Path) -> list[Requirement]:
    """A CSV export from Jira. Every issue is one requirement with its summary as criterion."""
    with open(export, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if rows and not {"Issue key", "Summary"} <= set(rows[0]):
        raise ValueError(f"{export}: erwartet die Spalten 'Issue key' und 'Summary'")
    return [
        Requirement(row["Issue key"], 1, _digest(row["Issue key"] + "\n" + row["Summary"]), row["Summary"],
                    [Criterion("AK-1", row["Summary"], row["Issue key"])], Path(export).name)
        for row in rows
    ]


def apply_approvals(specs: list[Requirement], approvals_file: Path) -> None:
    entries = json.loads(Path(approvals_file).read_text(encoding="utf-8-sig"))
    for spec in specs:
        spec.approvals += [
            Approval(e["by"], e["at"]) for e in entries
            if e["ref"] == spec.ref and e["version"] == spec.version
        ]
