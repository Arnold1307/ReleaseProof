"""Token usage from Claude Code session logs, priced at list price."""

import json

import pytest
from helpers import Repo

from releaseproof import cli, usage

PRICES = {"currency": "USD", "source": "Test", "models": {
    "claude-opus-5-5": {"input": 4, "output": 20, "cache_write_5m": 5, "cache_write_1h": 8, "cache_read": 0.2},
    "claude-haiku-5-5": {"input": 0.1, "output": 0.5, "cache_write_5m": 0.125, "cache_write_1h": 0.2,
                         "cache_read": 0.01, "long_prompt": {"over": 100000, "input": 0.5, "output": 2.5,
                                                              "cache_write_5m": 0.625, "cache_write_1h": 1,
                                                              "cache_read": 0.05}},
}}


def line(message_id, cwd, at="2026-12-12T10:00:00Z", model="claude-opus-5-5", speed="standard", **tokens):
    usage_block = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0,
                   "cache_creation_input_tokens": 0, "speed": speed, **tokens}
    return json.dumps({"type": "assistant", "timestamp": at, "cwd": str(cwd),
                       "message": {"id": message_id, "model": model, "usage": usage_block,
                                   "content": [{"type": "text", "text": "SECRET-CONTENT"}]}})


def write_logs(tmp_path, *lines):
    logs = tmp_path / "logs" / "project" / "session"
    logs.mkdir(parents=True)
    (logs / "a.jsonl").write_text("\n".join([*lines, "not json", '{"type":"user"}']) + "\n", encoding="utf-8")
    return tmp_path / "logs"


def test_each_answer_counts_once_inside_repo_and_window(tmp_path):
    repo = tmp_path / "repo"
    logs = write_logs(
        tmp_path,
        line("m1", repo, output_tokens=10), line("m1", repo, output_tokens=10),
        line("m2", repo / "sub", output_tokens=5),
        line("other-project", tmp_path / "repo-two", output_tokens=99),
        line("too-early", repo, at="2026-12-01T00:00:00Z", output_tokens=99),
        line("synthetic", repo, model="<synthetic>", output_tokens=99),
    )

    records = usage.collect(logs, [repo], "2026-12-11T00:00:00+01:00", "2026-12-13T00:00:00+01:00")

    assert sorted(r["id"] for r in records) == ["m1", "m2"]
    assert "SECRET-CONTENT" not in json.dumps(records)


def test_list_price_with_cache_and_long_prompt_tier(tmp_path):
    repo = tmp_path / "repo"
    logs = write_logs(
        tmp_path,
        line("a", repo, input_tokens=1_000_000, output_tokens=1_000_000, cache_read_input_tokens=1_000_000,
             cache_creation_input_tokens=2_000_000,
             cache_creation={"ephemeral_5m_input_tokens": 1_000_000, "ephemeral_1h_input_tokens": 1_000_000}),
        line("short", repo, model="claude-haiku-5-5", input_tokens=100_000),
        line("long", repo, model="claude-haiku-5-5", input_tokens=1, cache_read_input_tokens=100_000),
    )

    summary = usage.summarise(usage.collect(logs, [repo]), PRICES)

    opus, haiku = summary["models"]["claude-opus-5-5"], summary["models"]["claude-haiku-5-5"]
    assert opus["cost"] == pytest.approx(4 + 20 + 0.2 + 5 + 8)
    assert haiku["cost"] == pytest.approx(0.1 * 0.1 + 0.5 / 1e6 + 0.05 * 0.1)
    assert summary["cost"] == pytest.approx(opus["cost"] + haiku["cost"])


def test_unknown_model_and_fast_mode_are_not_priced_by_guessing(tmp_path):
    repo = tmp_path / "repo"
    logs = write_logs(tmp_path, line("a", repo, model="qwen", input_tokens=5),
                      line("b", repo, speed="fast", input_tokens=5))

    summary = usage.summarise(usage.collect(logs, [repo]), PRICES)

    assert summary["cost"] is None
    assert summary["unpriced"] == ["claude-opus-5-5:fast", "qwen"]
    assert summary["models"]["qwen"]["input"] == 5


def test_export_then_release_reports_tokens_and_list_price(tmp_path, monkeypatch):
    (tmp_path / "repo").mkdir()
    repo = Repo(tmp_path / "repo")
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2026-12-11T00:00:00+00:00")
    repo.commit("base")
    repo.git("tag", "v0")
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2026-12-13T00:00:00+00:00")
    repo.commit("work")
    logs = write_logs(tmp_path, line("a", repo.path, output_tokens=1_000_000))
    prices = tmp_path / "prices.json"
    prices.write_text(json.dumps(PRICES), encoding="utf-8")
    exported, out = tmp_path / "usage.json", tmp_path / "out"

    assert cli.main(["usage", "--repo", str(repo.path), "--from", "v0", "--claude-logs", str(logs), "--out", str(exported)]) == 0
    assert cli.main(["release", "--repo", str(repo.path), "--id", "v1", "--from", "v0", "--env", "staging",
                     "--usage", str(exported), "--usage", str(exported), "--prices", str(prices),
                     "--db", str(tmp_path / "n.db"), "--out", str(out)]) == 0

    annex = json.loads((out / "annex.json").read_text(encoding="utf-8"))
    assert annex["local_ai_usage"]["models"]["claude-opus-5-5"]["output"] == 1_000_000  # same id counted once
    assert annex["local_ai_usage"]["cost"] == pytest.approx(20)
    assert json.loads((out / "evidence.json").read_text(encoding="utf-8"))["ai_usage"] == []


def test_a_removed_worktree_can_be_named(tmp_path):
    (tmp_path / "repo").mkdir()
    repo = Repo(tmp_path / "repo")
    repo.commit("base")
    logs = write_logs(tmp_path, line("a", tmp_path / "gone-worktree", at="2000-01-01T00:00:00Z", output_tokens=1))
    out = tmp_path / "u.json"
    base = ["usage", "--repo", str(repo.path), "--claude-logs", str(logs), "--out", str(out)]

    cli.main(base)
    assert json.loads(out.read_text(encoding="utf-8")) == []

    cli.main([*base, "--also", str(tmp_path / "gone-worktree")])
    assert [r["id"] for r in json.loads(out.read_text(encoding="utf-8"))] == ["a"]
