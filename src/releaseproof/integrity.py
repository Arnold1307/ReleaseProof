"""Writes a bundle with checksums and an optional SSH signature, and verifies it offline."""

import hashlib
import json
import subprocess
from pathlib import Path

from releaseproof.evidence import canonical_hash

SUMS = "SHA256SUMS"
# Keep the legacy signing namespace stable so existing bundles remain verifiable.
NAMESPACE = "nachweis"
# in-toto Statement v1 over the bundle files. Written into the bundle and covered by SHA256SUMS and the signature.
STATEMENT = "attestation.intoto.json"
STATEMENT_TYPE = "https://in-toto.io/Statement/v1"
PREDICATE_TYPE = "urn:releaseproof:sdlc-evidence/v1"
# The bundle files the statement does not describe: the checksum file, its signature and the statement itself.
_NOT_SUBJECTS = {SUMS, SUMS + ".sig", STATEMENT}


def _statement(files: dict[str, bytes]) -> bytes:
    """Subjects are the bundle files with their SHA-256 digests; the predicate names the evidence hash."""
    subjects = [{"name": name, "digest": {"sha256": hashlib.sha256(content).hexdigest()}}
                for name, content in sorted(files.items()) if name not in _NOT_SUBJECTS]
    predicate: dict = {}
    if "evidence.json" in files:
        document = json.loads(files["evidence.json"].decode("utf-8"))
        predicate["evidenceHash"] = document.get("integrity", {}).get("hash")
    statement = {"_type": STATEMENT_TYPE, "subject": subjects,
                 "predicateType": PREDICATE_TYPE, "predicate": predicate}
    return (json.dumps(statement, indent=2, sort_keys=True) + "\n").encode("utf-8")


def write(directory: Path, files: dict[str, bytes], key: Path | None = None) -> None:
    directory = Path(directory)
    if directory.exists() and any(directory.iterdir()):
        raise ValueError(f"{directory} ist nicht leer; ein Nachweis wird nie überschrieben")
    directory.mkdir(parents=True, exist_ok=True)
    files = {**files, STATEMENT: _statement(files)}
    for name, content in files.items():
        (directory / name).write_bytes(content)
    sums = "".join(f"{hashlib.sha256(files[name]).hexdigest()}  {name}\n" for name in sorted(files))
    (directory / SUMS).write_bytes(sums.encode("utf-8"))
    if key:
        result = subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", NAMESPACE,
                                 str(directory / SUMS)], capture_output=True, text=True)
        if result.returncode != 0:
            raise ValueError(f"Signieren fehlgeschlagen: {result.stderr.strip()}")


def _check_statement(directory: Path) -> list[str]:
    """Checks that the in-toto statement describes exactly the files of the bundle. Bundles without one stay valid."""
    path = directory / STATEMENT
    if not path.is_file():
        return []
    try:
        statement = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return [f"{STATEMENT} ist kein gültiges JSON"]
    problems = []
    if statement.get("_type") != STATEMENT_TYPE:
        problems.append(f"{STATEMENT} hat einen fremden Typ")
    described = set()
    for subject in statement.get("subject", []):
        name = subject.get("name", "")
        described.add(name)
        file = directory / name
        digest = subject.get("digest", {}).get("sha256")
        if Path(name).name != name or not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            problems.append(f"{name} passt nicht zum Herkunftsnachweis")
    for entry in directory.iterdir():
        if entry.name not in described and entry.name not in _NOT_SUBJECTS:
            problems.append(f"{entry.name} ist im Herkunftsnachweis nicht beschrieben")
    return problems


def verify(directory: Path, allowed_signers: Path | None = None, identity: str | None = None) -> list[str]:
    """Problems found; an empty list means everything that was checked holds."""
    directory = Path(directory)
    sums = directory / SUMS
    if not sums.is_file():
        return [f"{SUMS} fehlt"]
    problems, listed = [], set()
    for line in sums.read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        listed.add(name)
        file = directory / name
        if Path(name).name != name or not file.is_file():
            problems.append(f"{name} fehlt")
        elif hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            problems.append(f"{name} wurde verändert")
    problems += [f"{p.name} steht nicht in {SUMS}" for p in directory.iterdir()
                 if p.name not in listed | {SUMS, SUMS + ".sig"}]
    problems += _check_statement(directory)
    evidence = directory / "evidence.json"
    if evidence.is_file():
        document = json.loads(evidence.read_text(encoding="utf-8"))
        if canonical_hash(document) != document.get("integrity", {}).get("hash"):
            problems.append("evidence.json passt nicht zu seinem eigenen Hash")
    else:
        problems.append("evidence.json fehlt")
    if allowed_signers:
        signature = directory / (SUMS + ".sig")
        if not signature.is_file():
            problems.append("keine Signatur vorhanden")
        else:
            result = subprocess.run(
                ["ssh-keygen", "-Y", "verify", "-f", str(allowed_signers), "-I", identity or "", "-n", NAMESPACE,
                 "-s", str(signature)], input=sums.read_bytes(), capture_output=True)
            if result.returncode != 0:
                problems.append("Signatur ungültig oder von unbekanntem Schlüssel")
    return problems
