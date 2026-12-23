"""Approvals from the forge and the evidence document built from them."""

import json
from pathlib import Path

import jsonschema
from helpers import Repo

from releaseproof import evidence, forge, page, report
from releaseproof.gitrepo import Git

SCHEMA = json.loads((Path(__file__).parent / "schemas" / "sdlc-evidence-v1.schema.json").read_text(encoding="utf-8"))
FACTORY_SPEC = (Path(__file__).parent / "schemas" / "factory-spec-example.md").read_text(encoding="utf-8")


def fake_api(responses):
    def fetch(url, headers):
        for suffix, body in responses.items():
            if url.split("?")[0].endswith(suffix):
                return body
        raise AssertionError(f"unexpected call {url}")
    return fetch


def github(reviews, author="ada", merged_at="2026-12-01T12:00:00Z"):
    return forge.GitHub("o/r", "token", fetch=fake_api({
        "/commits/abc/pulls": [{"number": 1, "merged_at": merged_at, "user": {"login": author},
                                "head": {"sha": "head2"}}],
        "/pulls/1/reviews": reviews,
    }))


def review(login, state="APPROVED", commit="head2", kind="User", at="2026-12-01T11:00:00Z"):
    return {"user": {"login": login, "type": kind}, "state": state, "commit_id": commit, "submitted_at": at}


def test_github_approval_by_another_human_counts():
    approval = github([review("petra")]).approval("abc")

    assert (approval.by, approval.at) == ("petra", "2026-12-01T11:00:00Z")


def test_github_ignores_self_bot_stale_and_withdrawn_approvals():
    for reviews in (
        [review("ada")],
        [review("helper", kind="Bot")],
        [review("petra", commit="head1")],
        [review("petra"), review("petra", "CHANGES_REQUESTED", at="2026-12-01T11:30:00Z")],
        [review("petra"), review("petra", "DISMISSED")],
    ):
        assert github(reviews).approval("abc") is None, reviews


def test_github_unmerged_pull_request_is_no_approval():
    assert github([review("petra")], merged_at=None).approval("abc") is None


def test_gitlab_approval_excludes_the_author():
    client = forge.GitLab("group/project", "token", fetch=fake_api({
        "/repository/commits/abc/merge_requests": [{"iid": 4, "state": "merged", "author": {"username": "ada"}}],
        "/merge_requests/4/approvals": {"approved_by": [
            {"user": {"username": "ada"}, "approved_at": "2026-12-01T10:00:00.000Z"},
            {"user": {"username": "petra"}, "approved_at": "2026-12-01T11:00:00.000Z"},
        ]},
    }))

    assert client.approval("abc").by == "petra"


def build(repo, start, **options):
    options.setdefault("release_id", "v1")
    options.setdefault("environment", "staging")
    options.setdefault("built_by", "ci")
    return evidence.build(Git(repo.path), start, "HEAD", **options)


class Approves:
    def request_text(self, sha):
        return ""

    def approval(self, sha):
        return forge.Approval("petra", "2026-12-01T11:00:00Z")


def test_change_without_requirement_and_approval_shows_as_gaps(tmp_path):
    repo = Repo(tmp_path)
    base = repo.commit("base")
    repo.commit("quick fix")

    result = build(repo, base)

    jsonschema.validate(result.evidence, SCHEMA)
    assert result.evidence["status"] == "with_gaps"
    assert {g["code"] for g in result.evidence["gaps"]} == {
        "SPEC_WITHOUT_APPROVAL", "MERGE_WITHOUT_HUMAN_APPROVAL", "MERGE_WITHOUT_REVIEW_REPORT"}


def test_fully_backed_release_is_complete(tmp_path):
    repo = Repo(tmp_path)
    base = repo.commit("base")
    repo.commit("spec", {"specs/SPEC-21.md": FACTORY_SPEC,
                         "tests/test_export.py": "# SPEC-21#AK-1 SPEC-21#AK-2 SPEC-21#AK-3\n"})
    base = repo.git("rev-parse", "HEAD")
    merge = repo.merge("feature", "Merge export", ["export\n\nSpec-Ref: SPEC-21\nTask-Ref: T-1"])
    reviews = {merge: {"hash": "sha256:" + "a" * 64,
                       "findings": {"critical": 0, "high": 0, "medium": 0, "low": 0},
                       "criterion_coverage": []}}
    costs = [{"event_id": "550e8400-e29b-41d4-a716-446655440000", "spec_ref": "SPEC-21", "task_ref": "T-1",
              "service": "gateway", "model": "claude", "model_version": "5", "data_class": "internal",
              "cost_eur": 0.42, "occurred_at": "2026-12-01T09:00:00Z"},
             {"event_id": "550e8400-e29b-41d4-a716-446655440001", "spec_ref": "SPEC-99", "task_ref": None,
              "service": "gateway", "model": "claude", "model_version": "5", "data_class": "internal",
              "cost_eur": 9.0, "occurred_at": "2026-12-01T09:00:00Z"}]
    approvals = tmp_path.parent / "approvals.json"
    approvals.write_text(json.dumps([{"ref": "SPEC-21", "version": 3, "by": "petra",
                                      "at": "2026-11-30T10:00:00Z"}]), encoding="utf-8")

    result = build(repo, base, forge=Approves(), reviews=reviews, costs=costs, approvals=approvals)

    jsonschema.validate(result.evidence, SCHEMA)
    assert result.evidence["gaps"] == []
    assert result.evidence["status"] == "complete"
    [change] = result.evidence["changes"]
    assert (change["task_ref"], change["spec_refs"]) == ("T-1", ["SPEC-21"])
    assert [u["cost_eur"] for u in result.evidence["ai_usage"]] == [0.42]


def test_unknown_reference_is_not_treated_as_a_requirement(tmp_path):
    repo = Repo(tmp_path)
    base = repo.commit("base")
    repo.commit("work\n\nSpec-Ref: SPEC-404")

    result = build(repo, base)

    assert result.evidence["changes"][0]["spec_refs"] == []
    assert any("SPEC-404" in g["reason"] for g in result.evidence["gaps"])


def test_trailer_approval_needs_the_opt_in(tmp_path):
    repo = Repo(tmp_path)
    base = repo.commit("base")
    repo.commit("work\n\nApproved-by: Petra <petra@example.com>")

    strict = build(repo, base).evidence["changes"][0]["merge"]["human_approval"]
    trusting = build(repo, base, trust_trailers=True).evidence["changes"][0]["merge"]["human_approval"]

    assert strict is None
    assert trusting["by"] == "petra@example.com (Commit-Trailer)"  # self-declared, and it says so


def test_annex_reports_ai_share_and_keeps_unknown_apart(tmp_path):
    repo = Repo(tmp_path)
    base = repo.commit("base")
    repo.commit("a\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
    repo.commit("b")

    annex = build(repo, base).annex

    assert [bool(c["ai"]) for c in annex["changes"]] == [True, False]
    assert annex["summary"] == {"changes": 2, "without_requirement": 2, "without_approval": 2,
                                "update_bot_without_requirement": 0,
                                "with_ai_record": 1, "ai_unknown": 1, "cost_eur": None,
                                "cost_entries_unassigned": 0}


def test_a_word_in_a_message_is_not_a_requirement_reference(tmp_path):
    repo = Repo(tmp_path)
    repo.commit("spec", {"openspec/specs/export/spec.md": "# Export\n### Requirement: CSV\n"})
    base = repo.git("rev-parse", "HEAD")
    repo.commit("fix the export button")
    repo.commit("work\n\nSpec-Ref: export")

    changes = build(repo, base).evidence["changes"]

    assert [c["spec_refs"] for c in changes] == [[], ["export"]]


def test_costs_that_match_no_requirement_are_reported_not_dropped(tmp_path):
    repo = Repo(tmp_path)
    base = repo.commit("base")
    repo.commit("work")

    summary = build(repo, base, costs=[{"spec_ref": "SPEC-99", "cost_eur": 3.0}]).annex["summary"]

    assert (summary["cost_eur"], summary["cost_entries_unassigned"]) == (None, 1)


def test_pending_review_does_not_withdraw_an_approval():
    pending = {"user": {"login": "petra", "type": "User"}, "state": "PENDING", "commit_id": "head2"}

    assert github([review("petra"), pending]).approval("abc").by == "petra"


def test_github_request_text_comes_only_from_the_request_that_made_the_commit():
    pull = {"number": 1, "merged_at": "2026-12-01T12:00:00Z", "merge_commit_sha": "abc", "title": "SPEC-21 Login",
            "body": None}
    release = {**pull, "number": 2, "merge_commit_sha": "def", "title": "Release", "body": "SPEC-99"}
    closed = {**pull, "number": 3, "merged_at": None, "title": "SPEC-98"}
    client = forge.GitHub("o/r", "token", fetch=fake_api({"/commits/abc/pulls": [pull, release, closed]}))

    assert client.request_text("abc").strip() == "SPEC-21 Login"


def test_gitlab_request_text_accepts_squash_commits():
    request = {"iid": 4, "state": "merged", "title": "Login", "description": "Spec-Ref: SPEC-21",
               "merge_commit_sha": None, "squash_commit_sha": "abc", "sha": "head"}
    client = forge.GitLab("g/p", "token", fetch=fake_api({"/repository/commits/abc/merge_requests": [request]}))

    assert "Spec-Ref: SPEC-21" in client.request_text("abc")


class NamesSpec(Approves):
    def request_text(self, sha):
        return "Login\n\nSpec-Ref: SPEC-21\nApproved-by: Eve <eve@example.com>"


def test_requirement_from_the_pull_request_counts_and_stays_recognisable(tmp_path):
    repo = Repo(tmp_path)
    base = repo.commit("base", {"specs/SPEC-21.md": FACTORY_SPEC})
    repo.commit("Login (#7)")
    repo.commit("Logout\n\nSpec-Ref: SPEC-21")

    result = build(repo, base, forge=NamesSpec())

    jsonschema.validate(result.evidence, SCHEMA)
    assert [c["requirements"] for c in result.annex["changes"]] == [["SPEC-21"], ["SPEC-21"]]
    assert [c["requirements_from_request"] for c in result.annex["changes"]] == [["SPEC-21"], []]
    assert "nur im Pull/Merge Request" in "\n".join(report.audit(result, "x"))
    assert "nur im Request" in page.html(result, True)


def test_unasked_forge_does_not_link_requirements(tmp_path):
    repo = Repo(tmp_path)
    base = repo.commit("base", {"specs/SPEC-21.md": FACTORY_SPEC})
    repo.commit("Login (#7)")

    assert build(repo, base).annex["summary"]["without_requirement"] == 1
