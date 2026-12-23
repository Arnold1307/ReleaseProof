"""The audit question, the selectable gate and the HTML report."""

import json
import subprocess
from pathlib import Path

import pytest
from helpers import Repo

from releaseproof import cli, evidence, forge, page
from releaseproof.gitrepo import Git, GitError

FACTORY_SPEC = (Path(__file__).parent / "schemas" / "factory-spec-example.md").read_text(encoding="utf-8")


def payment_repo(path):
    repo = Repo(path)
    repo.commit("base", {"specs/SPEC-21.md": FACTORY_SPEC, "README.md": "x"})
    repo.git("tag", "v0")
    repo.commit("Zahlung einführen\n\nSpec-Ref: SPEC-21\nApproved-by: Petra <petra@example.com>",
                {"src/payment/pay.py": "a = 1\n"})
    repo.git("switch", "-q", "-c", "fix")
    repo.commit("Rundung", {"src/payment/pay.py": "a = 2\n"})
    repo.git("switch", "-q", "main")
    repo.commit("Doku", {"README.md": "y"})
    repo.git("merge", "-q", "--no-ff", "-m", "Merge fix", "fix")
    return repo


def test_audit_answers_who_and_why_for_a_path_newest_first(tmp_path, capsys):
    repo = payment_repo(tmp_path / "r")

    assert cli.main(["audit", "src/payment", "--repo", str(repo.path), "--trust-trailers"]) == 0

    out = capsys.readouterr().out
    assert out.index("Merge fix") < out.index("Zahlung einführen")
    assert "Doku" not in out
    assert "SPEC-21" in out and "petra@example.com" in out


def test_audit_limit_keeps_the_newest_change(tmp_path, capsys):
    repo = payment_repo(tmp_path / "r")

    cli.main(["audit", "src/payment/pay.py", "--repo", str(repo.path), "--limit", "1"])

    out = capsys.readouterr().out
    assert "Merge fix" in out and "Zahlung einführen" not in out


def test_audit_never_reports_an_unasked_forge_as_missing_approval(tmp_path, capsys):
    repo = payment_repo(tmp_path / "r")

    cli.main(["audit", "src/payment", "--repo", str(repo.path)])

    out = capsys.readouterr().out
    assert "nicht abgefragt" in out
    assert "Freigabe:    keine" not in out


def test_audit_of_an_unknown_path_is_an_error_not_an_empty_answer(tmp_path, capsys):
    repo = payment_repo(tmp_path / "r")

    assert cli.main(["audit", "src/paymnt", "--repo", str(repo.path)]) == 2
    assert "src/paymnt" in capsys.readouterr().err


def test_audit_json_is_machine_readable(tmp_path, capsys):
    repo = payment_repo(tmp_path / "r")

    cli.main(["audit", "src/payment", "--repo", str(repo.path), "--json", "--trust-trailers"])

    answer = json.loads(capsys.readouterr().out)
    assert answer["path"] == "src/payment"
    assert answer["approvals_checked"] is True
    assert [c["requirements"] for c in answer["changes"]] == [[], ["SPEC-21"]]


@pytest.mark.parametrize("gate, code", [("requirement", 0), ("approval", 1), ("review", 1),
                                        ("requirement,approval", 1)])
def test_gate_fails_only_on_the_chosen_kinds(tmp_path, gate, code):
    repo = Repo(tmp_path / "r")
    repo.commit("base", {"specs/SPEC-21.md": FACTORY_SPEC})
    repo.git("tag", "v0")
    repo.commit("work\n\nSpec-Ref: SPEC-21")
    approvals = tmp_path / "a.json"
    approvals.write_text(json.dumps([{"ref": "SPEC-21", "version": 3, "by": "petra",
                                      "at": "2026-12-01T10:00:00Z"}]), encoding="utf-8")

    assert cli.main(["gaps", "--repo", str(repo.path), "--from", "v0", "--out", str(tmp_path / "g"),
                     "--approvals", str(approvals), "--trust-trailers", "--fail-on", gate]) == code


def test_gate_rejects_a_misspelled_kind(tmp_path):
    repo = Repo(tmp_path / "r")
    repo.commit("base")

    with pytest.raises(SystemExit) as stop:
        cli.main(["gaps", "--repo", str(repo.path), "--out", str(tmp_path / "g"), "--fail-on", "aproval"])
    assert stop.value.code == 2


def test_gap_report_groups_gaps_and_says_what_helps(tmp_path):
    repo = Repo(tmp_path / "r")
    repo.commit("one")
    repo.commit("two")

    cli.main(["gaps", "--repo", str(repo.path), "--out", str(tmp_path / "g")])

    text = (tmp_path / "g" / "gaps.md").read_text(encoding="utf-8")
    assert text.startswith("# Lückenbericht\n")
    assert "simulated" not in text
    assert "### Anforderung (2)" in text
    assert "Spec-Ref:" in text


def test_html_report_escapes_commit_text_and_loads_nothing(tmp_path):
    repo = Repo(tmp_path / "r")
    repo.commit("<script>alert(1)</script> & co")

    cli.main(["gaps", "--repo", str(repo.path), "--out", str(tmp_path / "g")])

    html = (tmp_path / "g" / "gaps.html").read_text(encoding="utf-8")
    assert "<script>alert(1)" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; co" in html
    assert "http://" not in html and "https://" not in html
    assert "nicht abgefragt" in html


def test_html_report_marks_complete_and_open_changes(tmp_path):
    repo = payment_repo(tmp_path / "r")
    result = evidence.build(Git(repo.path), "v0", "HEAD", release_id="v1", environment="staging",
                            built_by="ci", trust_trailers=True)

    html = page.html(result, True)

    assert html.count('data-open="1"') == 2
    assert html.count('data-open="0"') == 1


@pytest.mark.parametrize("url, slug", [
    ("https://github.com/acme/shop.git", ("github", "acme/shop")),
    ("https://user:secret@github.com/acme/shop", ("github", "acme/shop")),
    ("git@github.com:acme/shop.git", ("github", "acme/shop")),
    ("ssh://git@gitlab.com/group/sub/shop.git", ("gitlab", "group/sub/shop")),
    ("https://git.example.com/acme/shop.git", None),
    ("C:/work/shop", None),
])
def test_forge_is_read_from_the_remote(url, slug):
    assert forge.from_remote(url) == slug


def test_slug_defaults_to_the_origin_remote(tmp_path, monkeypatch):
    repo = Repo(tmp_path / "r")
    repo.commit("base")
    repo.git("remote", "add", "origin", "https://github.com/acme/shop.git")
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    args = cli._parser().parse_args(["gaps", "--repo", str(repo.path), "--out", "x", "--forge", "github"])

    assert cli._forge(args).base.endswith("/repos/acme/shop")


def test_reading_history_does_not_start_git_per_commit(tmp_path, monkeypatch):
    repo = Repo(tmp_path / "r")
    for number in range(12):
        repo.commit(f"c{number}\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
    calls = []
    original = subprocess.run
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: calls.append(a) or original(*a, **k))

    result = evidence.build(Git(repo.path), None, "HEAD", release_id="v1", environment="staging", built_by="ci")

    assert result.annex["summary"]["with_ai_record"] == 12
    assert len(calls) < 12


def test_unreadable_repository_stays_an_error(tmp_path):
    with pytest.raises(GitError):
        Git(tmp_path / "missing").changes(None, "HEAD")


def test_shallow_clone_is_an_error_instead_of_a_wrong_answer(tmp_path, capsys):
    repo = payment_repo(tmp_path / "r")
    subprocess.run(["git", "clone", "-q", "--depth", "1", repo.path.as_uri(), str(tmp_path / "s")], check=True)

    assert cli.main(["audit", "src/payment", "--repo", str(tmp_path / "s")]) == 2
    assert "fetch-depth: 0" in capsys.readouterr().err


def test_pull_request_gate_sees_the_branch_commits(tmp_path):
    """A pull request build checks out a merge of base and branch; --from is the base."""
    repo = Repo(tmp_path / "r")
    repo.commit("base", {"specs/SPEC-21.md": FACTORY_SPEC})
    base = repo.git("rev-parse", "HEAD")
    repo.merge("ohne", "Merge ohne", ["work"])
    command = ["gaps", "--repo", str(repo.path), "--from", base, "--fail-on", "requirement"]
    approvals = tmp_path / "a.json"
    approvals.write_text(json.dumps([{"ref": "SPEC-21", "version": 3, "by": "petra",
                                      "at": "2026-12-01T10:00:00Z"}]), encoding="utf-8")
    assert cli.main([*command, "--out", str(tmp_path / "1")]) == 1

    base = repo.git("rev-parse", "HEAD")
    repo.merge("mit", "Merge mit", ["work\n\nSpec-Ref: SPEC-21"])
    command[4] = base
    assert cli.main([*command, "--approvals", str(approvals), "--out", str(tmp_path / "2")]) == 0


def test_approval_gate_without_a_source_is_an_error(tmp_path, capsys):
    repo = Repo(tmp_path / "r")
    repo.commit("base")

    assert cli.main(["gaps", "--repo", str(repo.path), "--out", str(tmp_path / "g"), "--fail-on", "approval"]) == 2
    assert "--forge" in capsys.readouterr().err


def test_unasked_approvals_are_unknown_in_console_and_reports(tmp_path, capsys):
    repo = Repo(tmp_path / "r")
    repo.commit("base")

    cli.main(["gaps", "--repo", str(repo.path), "--out", str(tmp_path / "g")])

    text = (tmp_path / "g" / "gaps.md").read_text(encoding="utf-8")
    assert "Freigaben nicht abgefragt" in capsys.readouterr().out
    assert "zweite Person: nicht abgefragt" in text
    assert "keine Freigabe durch" not in text


def test_update_bots_are_counted_apart_but_still_block(tmp_path, capsys):
    """The author name can be set by anyone, so it must not open the gate."""
    repo = Repo(tmp_path / "r")
    repo.commit("base")
    repo.git("tag", "v0")
    repo.commit("von Hand")
    repo.git("config", "user.name", "dependabot[bot]")
    repo.git("switch", "-q", "-c", "bump")
    repo.commit("bump lib")
    repo.git("switch", "-q", "main")
    repo.git("config", "user.name", "Ada Author")
    repo.git("merge", "-q", "--no-ff", "-m", "Merge bump", "bump")

    code = cli.main(["gaps", "--repo", str(repo.path), "--from", "v0", "--out", str(tmp_path / "g"),
                     "--fail-on", "requirement"])

    assert code == 1
    assert "2 ohne Anforderung, davon 1 von Update-Bots" in capsys.readouterr().out
    assert (tmp_path / "g" / "gaps.html").read_text(encoding="utf-8").count("· Update-Bot") == 1


def test_commit_written_by_actor_is_traceable(tmp_path, capsys):
    """The message ACTOR writes (AgentCommitMessage) must close the chain from change to requirement and model."""
    repo = Repo(tmp_path / "r")
    repo.commit("base", {"specs/SPEC-21.md": FACTORY_SPEC})
    repo.commit("actor code: Retry einbauen\n\nSpec-Ref: SPEC-21\n"
                "Task-Ref: 11111111-2222-3333-4444-555555555555\nAssisted-by: ACTOR (gpt-5)\n",
                {"src/retry.py": "x\n"})

    cli.main(["audit", "src/retry.py", "--repo", str(repo.path)])

    out = capsys.readouterr().out
    assert "Anforderung: SPEC-21" in out
    assert "ACTOR (gpt-5)" in out
