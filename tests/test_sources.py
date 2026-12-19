"""Reading changes, requirements and AI provenance out of a repository."""

import json
from pathlib import Path

from helpers import Repo

from releaseproof import provenance, requirements
from releaseproof.gitrepo import Git

FACTORY_SPEC = (Path(__file__).parent / "schemas" / "factory-spec-example.md").read_text(encoding="utf-8")


def test_merge_is_one_change_with_its_branch_commits(tmp_path):
    repo = Repo(tmp_path)
    base = repo.commit("base")
    merge = repo.merge("feature", "Merge feature", ["first\n\nSpec-Ref: SPEC-21", "second"])
    direct = repo.commit("hotfix")

    changes = Git(tmp_path).changes(base, "HEAD")

    assert [c.sha for c in changes] == [merge, direct]
    assert len(changes[0].commits) == 3
    assert "Spec-Ref: SPEC-21" in changes[0].text
    assert changes[1].commits == [direct]


def test_factory_spec_is_imported_from_the_release_revision(tmp_path):
    repo = Repo(tmp_path)
    repo.commit("spec", {"specs/SPEC-21.md": FACTORY_SPEC})
    (tmp_path / "specs" / "SPEC-21.md").write_text("changed after the release", encoding="utf-8")

    [spec] = requirements.load(Git(tmp_path), "HEAD")

    assert (spec.ref, spec.version) == ("SPEC-21", 3)
    assert spec.checksum.startswith("sha256:b8a4517f")
    assert [c.id for c in spec.criteria] == ["AK-1", "AK-2", "AK-3"]
    assert "403" in spec.criteria[2].text
    assert spec.approvals == []


def test_spec_kit_openspec_and_kiro_are_recognised(tmp_path):
    repo = Repo(tmp_path)
    repo.commit("specs", {
        "specs/001-login/spec.md": "# Login\n- **FR-001**: System MUST log users in\n- **FR-002**: System MUST log users out\n",
        "openspec/specs/export/spec.md": "# Export\n### Requirement: CSV download\nThe system SHALL export.\n",
        ".kiro/specs/search/requirements.md": "# Search\n### Requirement 1\nWHEN a user searches THE SYSTEM SHALL answer\n",
    })

    specs = {s.ref: s for s in requirements.load(Git(tmp_path), "HEAD")}

    assert set(specs) == {"001-login", "export", "search"}
    assert [(c.id, c.origin) for c in specs["001-login"].criteria] == [("AK-1", "FR-001"), ("AK-2", "FR-002")]
    assert specs["export"].criteria[0].text == "CSV download"
    assert specs["search"].criteria[0].text.startswith("WHEN a user searches")
    assert all(s.checksum.startswith("sha256:") and s.version == 1 for s in specs.values())


def test_jira_csv_export_becomes_requirements(tmp_path):
    export = tmp_path / "jira.csv"
    export.write_text('Issue key,Summary,Status\nPAY-7,"Refund, partial",Done\n', encoding="utf-8-sig")

    [issue] = requirements.load_jira(export)

    assert (issue.ref, issue.title) == ("PAY-7", "Refund, partial")
    assert issue.approvals == []  # a Jira status does not say who approved


def test_approvals_file_attaches_only_to_the_matching_version(tmp_path):
    repo = Repo(tmp_path)
    repo.commit("spec", {"specs/SPEC-21.md": FACTORY_SPEC})
    specs = requirements.load(Git(tmp_path), "HEAD")
    approvals = tmp_path / "approvals.json"
    approvals.write_text(json.dumps([
        {"ref": "SPEC-21", "version": 2, "by": "old", "at": "2026-12-01T10:00:00Z"},
        {"ref": "SPEC-21", "version": 3, "by": "petra", "at": "2026-12-02T10:00:00Z"},
    ]), encoding="utf-8")

    requirements.apply_approvals(specs, approvals)

    assert [a.by for a in specs[0].approvals] == ["petra"]


def test_git_ai_note_names_tool_and_model(tmp_path):
    repo = Repo(tmp_path)
    sha = repo.commit("work")
    note = ('src/a.py\n  s_abc::t_def 1-3\n---\n'
            '{"schema_version":"authorship/3.0.0","base_commit_sha":"x","prompts":{},'
            '"sessions":{"s_abc":{"agent_id":{"tool":"cursor","id":"1","model":"claude-sonnet-4-5"}}}}')
    repo.git("notes", "--ref=ai", "add", "-m", note, sha)
    [change] = Git(tmp_path).changes(None, "HEAD")

    found = provenance.detect(Git(tmp_path), change)

    assert [(p.source, p.tool, p.model) for p in found] == [("git-ai", "cursor", "claude-sonnet-4-5")]


def test_trailers_name_ai_but_not_human_co_authors(tmp_path):
    repo = Repo(tmp_path)
    repo.commit("work\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n"
                "Co-Authored-By: Claude Monet <monet@example.com>")
    [change] = Git(tmp_path).changes(None, "HEAD")

    found = provenance.detect(Git(tmp_path), change)

    assert [(p.source, p.tool, p.model) for p in found] == [("trailer", "Claude", "Claude Opus 5.5")]


def test_agent_trace_record_is_matched_by_revision(tmp_path):
    repo = Repo(tmp_path)
    sha = repo.commit("work")
    traces = tmp_path / "traces.jsonl"
    traces.write_text(json.dumps({
        "version": "0.1.0", "id": "550e8400-e29b-41d4-a716-446655440000",
        "timestamp": "2026-01-25T10:00:00Z", "vcs": {"type": "git", "revision": sha},
        "tool": {"name": "cursor", "version": "1"},
        "files": [{"path": "a", "conversations": [{
            "contributor": {"type": "ai", "model_id": "anthropic/claude-opus"},
            "ranges": [{"start_line": 1, "end_line": 2}]}]}],
    }) + "\n", encoding="utf-8")
    [change] = Git(tmp_path).changes(None, "HEAD")

    found = provenance.detect(Git(tmp_path), change, provenance.load_traces(traces))

    assert [(p.source, p.tool, p.model) for p in found] == [("agent-trace", "cursor", "anthropic/claude-opus")]
