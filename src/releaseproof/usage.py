"""Token usage from the session logs Claude Code writes on a developer's machine.

Covers what no gateway sees. Only model, time and token counts are read and exported, never content.
The log format is not a documented interface and Claude Code deletes old logs, so export per release.
"""

import datetime
import json
import os
from pathlib import Path

_TOKENS = ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")


def _norm(path) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def _time(stamp: str) -> datetime.datetime:
    return datetime.datetime.fromisoformat(stamp)


def _record(entry: dict) -> dict:
    message = entry["message"]
    used = message["usage"]
    split = used.get("cache_creation") or {}
    hour = split.get("ephemeral_1h_input_tokens") or 0
    return {
        "id": message["id"], "at": entry["timestamp"], "model": message["model"],
        "speed": used.get("speed") or "standard",
        "input": used.get("input_tokens") or 0, "output": used.get("output_tokens") or 0,
        "cache_read": used.get("cache_read_input_tokens") or 0,
        "cache_write_5m": (used.get("cache_creation_input_tokens") or 0) - hour, "cache_write_1h": hour,
    }


def collect(logs: Path, roots: list, since: str | None = None, until: str | None = None) -> list[dict]:
    """One record per model answer given inside ``roots`` after ``since`` up to ``until``."""
    if not Path(logs).is_dir():
        raise ValueError(f"{logs}: kein Ordner mit Claude-Code-Protokollen")
    wanted = [_norm(root) for root in roots]
    found: dict[str, dict] = {}
    for file in sorted(Path(logs).rglob("*.jsonl")):
        with open(file, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if '"usage"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                    if entry.get("type") != "assistant" or entry["message"]["model"] == "<synthetic>":
                        continue
                    cwd = _norm(entry["cwd"])
                    record = _record(entry)
                except (ValueError, KeyError, TypeError):
                    continue
                if not any(cwd == root or cwd.startswith(root + os.sep) for root in wanted):
                    continue
                at = _time(record["at"])
                if (since and at <= _time(since)) or (until and at > _time(until)):
                    continue
                # A streamed answer is logged once per content block, with the same usage each time.
                found[record["id"]] = record
    return list(found.values())


def merge(*groups: list[dict]) -> list[dict]:
    return list({record["id"]: record for group in groups for record in group}.values())


def _price(record: dict, entry: dict) -> float:
    tier = entry.get("long_prompt")
    prompt = sum(record[kind] for kind in _TOKENS if kind != "output")
    rates = tier if tier and prompt > tier["over"] else entry
    return sum(record[kind] * rates[kind] for kind in _TOKENS) / 1_000_000


def summarise(records: list[dict], prices: dict | None) -> dict:
    """Tokens per model, and the list price where one is known. Never a guessed price."""
    models: dict[str, dict] = {}
    for record in records:
        name = record["model"] if record["speed"] == "standard" else f"{record['model']}:{record['speed']}"
        total = models.setdefault(name, {"answers": 0, **dict.fromkeys(_TOKENS, 0), "cost": None})
        total["answers"] += 1
        for kind in _TOKENS:
            total[kind] += record[kind]
        entry = (prices or {}).get("models", {}).get(name)
        if entry:
            total["cost"] = (total["cost"] or 0) + _price(record, entry)
    costs = [m["cost"] for m in models.values() if m["cost"] is not None]
    return {
        "models": models,
        "cost": sum(costs) if costs else None,
        "currency": (prices or {}).get("currency"),
        "price_source": (prices or {}).get("source"),
        "unpriced": sorted(name for name, m in models.items() if m["cost"] is None),
    }
