"""Vorführung mit erfundenen Beispieldaten: python demo/run_demo.py [Zielordner]

Zeigt den ganzen Weg in unter einer Minute: Release mit sauberer und mit unsauberer Änderung,
Prüfung, Manipulation, Schwachstellenabfrage. Nichts davon stammt aus einem echten Projekt.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from releaseproof import cli  # noqa: E402

SPEC = """---
format: factory-spec/v1
ref: 'SPEC-7'
title: 'Bestellungen exportieren'
version: 1
state: approved
checksum: sha256:0000000000000000000000000000000000000000000000000000000000000007
---

## Akzeptanzkriterien

### AK-1

- **Gegeben** eine angemeldete Fachkraft
- **Wenn** sie den Export auslöst
- **Dann** erhält sie eine CSV-Datei

### AK-2

- **Gegeben** ein Benutzer ohne Leserecht
- **Wenn** er den Export aufruft
- **Dann** antwortet das System mit 403
"""


def git(repo: Path, *args: str, at: str = "") -> None:
    env = {**os.environ, "GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at} if at else None
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)


def commit(repo: Path, message: str, files: dict, at: str) -> None:
    for name, content in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(content, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", message, at=at)


def write(path: Path, value) -> Path:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def run(target: Path) -> Path:
    if target.exists():
        if not (target / ".demo").is_file():
            raise SystemExit(f"{target} existiert und ist kein Demo-Ordner; nichts gelöscht")
        shutil.rmtree(target, onerror=lambda func, path, _: (os.chmod(path, 0o700), func(path)))
    repo = target / "shop"
    repo.mkdir(parents=True)
    (target / ".demo").touch()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Anna Beispiel")
    git(repo, "config", "user.email", "anna@example.com")

    commit(repo, "Grundstand", {"README.md": "Beispiel"}, "2026-01-05T09:00:00+01:00")
    git(repo, "tag", "v1.0.0")
    commit(repo, "Export als CSV\n\nSpec-Ref: SPEC-7\nApproved-by: Petra <petra@example.com>\n"
                 "Co-Authored-By: Claude <noreply@anthropic.com>",
           {"docs/specs/SPEC-7.md": SPEC, "tests/test_export.py": "# SPEC-7#AK-1\n"}, "2026-01-06T11:00:00+01:00")
    commit(repo, "Schnell noch den Rabatt angepasst", {"src/rabatt.py": "RABATT = 0.5\n"},
           "2026-01-07T17:45:00+01:00")

    bom = write(target / "bom.json", {"bomFormat": "CycloneDX", "specVersion": "1.6", "components": [
        {"name": "log4j-core", "version": "2.14.1",
         "purl": "pkg:maven/org.apache.logging.log4j/log4j-core@2.14.1"}]})
    approvals = write(target / "approvals.json", [
        {"ref": "SPEC-7", "version": 1, "by": "petra@example.com", "at": "2026-01-05T15:00:00+01:00"}])
    used = write(target / "usage.json", [
        {"id": "demo-1", "at": "2026-01-06T10:30:00+01:00", "model": "claude-opus-5-5", "speed": "standard",
         "input": 2000, "output": 40000, "cache_read": 900000, "cache_write_5m": 0, "cache_write_1h": 60000}])
    advisory = write(target / "advisory.json", {"id": "BEISPIEL-1", "affected": [
        {"package": {"ecosystem": "Maven", "name": "org.apache.logging.log4j:log4j-core"},
         "ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "2.0.0"}, {"fixed": "2.15.0"}]}]}]})
    bundle = target / "releaseproof-v1.1.0"

    print("--- 1. Nachweis für v1.1.0")
    cli.main(["release", "--repo", str(repo), "--id", "v1.1.0", "--from", "v1.0.0", "--env", "staging",
              "--trust-trailers", "--approvals", str(approvals), "--sbom", str(bom), "--usage", str(used),
              "--prices", str(ROOT / "prices" / "claude-2026-12-13.json"), "--built-by", "demo",
              "--db", str(target / "releaseproof.db"), "--out", str(bundle)])
    print("--- 2. Auditfrage: Wer hat die letzte Änderung am Rabatt freigegeben, und wofür?")
    cli.main(["audit", "src/rabatt.py", "--repo", str(repo), "--trust-trailers"])
    print("--- 3. Prüfen")
    cli.main(["verify", str(bundle)])
    print("--- 4. Jemand löscht die Lücken aus dem Nachweis")
    tampered = target / "manipuliert"
    shutil.copytree(bundle, tampered)
    document = json.loads((tampered / "evidence.json").read_text(encoding="utf-8"))
    document["gaps"], document["status"] = [], "complete"
    write(tampered / "evidence.json", document)
    cli.main(["verify", str(tampered)])
    print("--- 5. Neue Schwachstelle: welche Releases sind betroffen?")
    cli.main(["affected", "--db", str(target / "releaseproof.db"), "--osv", str(advisory)])
    print(f"--- Bericht: {bundle / 'report.html'}")
    return bundle


if __name__ == "__main__":
    run(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out" / "demo")
