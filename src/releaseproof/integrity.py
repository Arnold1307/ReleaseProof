"""Writes a bundle with checksums and an optional SSH signature, and verifies it offline."""

import hashlib
import json
import subprocess
from pathlib import Path

from releaseproof.evidence import canonical_hash

SUMS = "SHA256SUMS"
# Keep the legacy signing namespace stable so existing bundles remain verifiable.
NAMESPACE = "nachweis"


def write(directory: Path, files: dict[str, bytes], key: Path | None = None) -> None:
    directory = Path(directory)
    if directory.exists() and any(directory.iterdir()):
        raise ValueError(f"{directory} ist nicht leer; ein Nachweis wird nie überschrieben")
    directory.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (directory / name).write_bytes(content)
    sums = "".join(f"{hashlib.sha256(files[name]).hexdigest()}  {name}\n" for name in sorted(files))
    (directory / SUMS).write_bytes(sums.encode("utf-8"))
    if key:
        result = subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", NAMESPACE,
                                 str(directory / SUMS)], capture_output=True, text=True)
        if result.returncode != 0:
            raise ValueError(f"Signieren fehlgeschlagen: {result.stderr.strip()}")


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
