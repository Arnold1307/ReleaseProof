"""Builds one sdlc-evidence/v1 document plus the annex for what the contract cannot hold."""

import datetime
import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from releaseproof import provenance, requirements
from releaseproof.gitrepo import Change, Git
from releaseproof.requirements import Approval, Requirement

_TEST_PATH = re.compile(r"(^|/)(tests?|e2e|integration_test)(/|$)|(_test|\.test|\.spec|Test|IT)\.\w+$")


@dataclass
class Result:
    evidence: dict
    annex: dict


def canonical_hash(document: dict) -> str:
    """The hash rule of sdlc-evidence/v1: canonical JSON without integrity.hash."""
    copy = json.loads(json.dumps(document))
    copy["integrity"].pop("hash", None)
    text = json.dumps(copy, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _trailers(text: str, key: str) -> list[str]:
    values = re.findall(rf"^{key}:\s*(.+?)\s*$", text, re.MULTILINE | re.IGNORECASE)
    return list(dict.fromkeys(part.strip() for value in values for part in value.split(",") if part.strip()))


def _linked(text: str, specs: dict[str, Requirement]) -> tuple[list[str], list[str]]:
    """References of known requirements, and trailer references that match nothing."""
    declared = _trailers(text, "Spec-Ref")
    # Only identifiers like SPEC-21 or 001-login count when merely mentioned; a name like "export" is a word.
    named = [ref for ref in specs if re.search(r"\d", ref) and "-" in ref
             and re.search(rf"(?<![\w-]){re.escape(ref)}(?![\w-])", text)]
    known = list(dict.fromkeys([r for r in declared if r in specs] + named))
    return known, [r for r in declared if r not in specs]


def _trailer_approval(change: Change) -> Approval | None:
    for value in _trailers(change.text, "Approved-by") + _trailers(change.text, "Reviewed-by"):
        address = re.search(r"<([^>]+)>", value)
        who = address.group(1) if address else value
        if who.lower() != change.author_email.lower():
            return Approval(f"{who} (Commit-Trailer)", change.committed_at)
    return None


def _criterion_evidence(git: Git, rev: str, ref: str, criterion) -> list[str]:
    hits: list[str] = []
    for name in dict.fromkeys([criterion.id, criterion.origin or criterion.id]):
        hits += git.files_mentioning(rev, f"{ref}#{name}")
    return sorted({path for path in hits if _TEST_PATH.search(path)})


def build(git: Git, start: str | None, end: str, *, release_id: str, environment: str, built_by: str,
          since: str | None = None, forge=None, trust_trailers: bool = False, jira: Path | None = None,
          approvals: Path | None = None, reviews: dict | None = None, costs: list | None = None,
          traces: Path | None = None, previous_hash: str | None = None, revision: int = 1,
          local_usage: dict | None = None, path: str | None = None, limit: int | None = None) -> Result:
    git.require_full_history()
    head = git.resolve(end)
    found = requirements.load(git, head) + (requirements.load_jira(jira) if jira else [])
    if approvals:
        requirements.apply_approvals(found, approvals)
    specs = {spec.ref: spec for spec in found}
    trace_records = provenance.load_traces(traces) if traces else {}

    gaps: list[dict] = []
    seen_gaps: set[tuple] = set()

    def gap(code: str, subject: str, reason: str) -> None:
        if (code, subject, reason) not in seen_gaps:
            seen_gaps.add((code, subject, reason))
            gaps.append({"code": code, "subject": subject, "reason": reason})

    asked = bool(forge or trust_trailers)
    changes, annex_changes, used = [], [], {}
    history = git.changes(start, head, since, path, limit)
    for change in history:
        refs, unknown = _linked(change.text, specs)
        # Many teams name the ticket only in the pull request. That text can still be edited after the merge,
        # so the annex keeps apart what the commits say and what only the request says.
        from_request: list[str] = []
        if forge and not refs:
            from_request, more = _linked(forge.request_text(change.sha), specs)
            refs, unknown = from_request, list(dict.fromkeys(unknown + more))
        label = f"{change.sha[:12]} {change.subject}"
        for ref in unknown:
            gap("SPEC_WITHOUT_APPROVAL", change.sha, f"{label}: verweist auf unbekannte Anforderung {ref}")
        if not refs and not unknown:
            gap("SPEC_WITHOUT_APPROVAL", change.sha, f"{label}: keine Anforderung genannt")
        used.update({ref: specs[ref] for ref in refs})

        approval = forge.approval(change.sha) if forge else None
        if approval is None and trust_trailers:
            approval = _trailer_approval(change)
        if approval is None:
            gap("MERGE_WITHOUT_HUMAN_APPROVAL", change.sha,
                f"{label}: " + ("keine Freigabe durch eine zweite Person" if asked else "Freigabe nicht abgefragt"))

        report = (reviews or {}).get(change.sha)
        if report is None:
            gap("MERGE_WITHOUT_REVIEW_REPORT", change.sha, f"{label}: kein Review-Bericht")

        tasks = _trailers(change.text, "Task-Ref")
        ai = provenance.detect(git, change, trace_records)
        changes.append({
            "task_ref": tasks[0] if tasks else f"merge:{change.sha[:12]}",
            "spec_refs": refs,
            "commits": change.commits,
            "merge": {"commit": change.sha, "human_approval": asdict(approval) if approval else None},
            "review_report": report,
            "review_feedback": [],
        })
        annex_changes.append({
            "commit": change.sha, "subject": change.subject, "author": change.author,
            "committed_at": change.committed_at, "requirements": refs,
            "requirements_from_request": from_request,
            "approved_by": approval.by if approval else None,
            "approved_at": approval.at if approval else None,
            "update_bot": change.update_bot,
            "ai": [asdict(item) for item in ai],
        })

    spec_entries = []
    for spec in used.values():
        if not spec.approvals:
            gap("SPEC_WITHOUT_APPROVAL", spec.ref, f"{spec.ref} v{spec.version}: keine Freigabe erfasst")
        criteria = []
        for criterion in spec.criteria:
            proof = _criterion_evidence(git, head, spec.ref, criterion)
            if not proof:
                gap("CRITERION_WITHOUT_EVIDENCE", f"{spec.ref}#{criterion.id}",
                    f"kein Test nennt {spec.ref}#{criterion.origin or criterion.id}")
            criteria.append({"id": criterion.id, "text": criterion.text, "evidence": proof})
        spec_entries.append({
            "ref": spec.ref, "version": spec.version, "checksum": spec.checksum,
            "approvals": [{"gate": 1, "by": a.by, "at": a.at} for a in spec.approvals],
            "criteria": criteria,
        })

    usage = [entry for entry in costs or [] if entry["spec_ref"] in used]
    document = {
        "schema_version": "sdlc-evidence/v1",
        "status": "with_gaps" if gaps else "complete",
        "release": {
            "id": release_id, "built_at": now(), "built_by": built_by, "environment": environment,
            "commit_range": {"from": git.resolve(start) if start else
                             (history[0].sha if history else head), "to": head},
            "revision": revision,
        },
        "specs": spec_entries,
        "changes": changes,
        "ai_usage": usage,
        "knowledge": [],
        "gaps": gaps,
        "integrity": {"hash_algorithm": "sha256", "previous_hash": previous_hash},
    }
    document["integrity"]["hash"] = canonical_hash(document)

    with_ai = sum(1 for c in annex_changes if c["ai"])
    annex = {
        "release_id": release_id,
        "summary": {
            "changes": len(annex_changes),
            "without_requirement": sum(1 for c in annex_changes if not c["requirements"]),
            "update_bot_without_requirement": sum(1 for c in annex_changes if c["update_bot"] and not c["requirements"]),
            "without_approval": sum(1 for c in annex_changes if not c["approved_by"]),
            "with_ai_record": with_ai,
            "ai_unknown": len(annex_changes) - with_ai,
            # None, not zero: nothing was recorded, which is not the same as free.
            "cost_eur": round(sum(u["cost_eur"] for u in usage), 4) if usage else None,
            "cost_entries_unassigned": len(costs or []) - len(usage),
        },
        # Without a source for approvals, a missing one is unknown and not a finding about the team.
        "approvals_checked": asked,
        "requirements": {ref: spec.title for ref, spec in used.items()},
        "changes": annex_changes,
        "local_ai_usage": local_usage,
    }
    return Result(document, annex)
