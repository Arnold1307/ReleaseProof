"""Does an OSV advisory hit the components of a release?

Three answers, because "not affected" must never mean "could not tell".
"""

import re
import urllib.parse
from dataclasses import dataclass

from releaseproof.sbom import Component

_PURL_TYPES = {"Maven": "maven", "npm": "npm", "PyPI": "pypi", "Pub": "pub", "Go": "golang",
               "NuGet": "nuget", "crates.io": "cargo"}
_VERSION = re.compile(r"^v?(\d+(?:\.\d+)*)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")


@dataclass
class Finding:
    status: str  # betroffen | unklar | nicht gefunden
    details: list[str]


def _key(version: str):
    match = _VERSION.match(version)
    if not match:
        return None
    numbers = [int(part) for part in match.group(1).split(".")]
    while len(numbers) > 1 and numbers[-1] == 0:
        numbers.pop()
    pre = match.group(2)
    if pre is None:
        return numbers, (1,)
    return numbers, (0, *((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")))


def compare(left: str, right: str) -> int | None:
    """-1, 0, 1, or None if the two cannot be ordered reliably."""
    a, b = _key(left), _key(right)
    if a is None or b is None:
        return None
    return (a > b) - (a < b)


def _in_range(version: str, events: list[dict]) -> bool | None:
    ordered = [(kind, value) for event in events for kind, value in event.items() if kind != "limit"]
    if any(value != "0" and _key(value) is None for _, value in ordered) or _key(version) is None:
        return None
    ordered.sort(key=lambda item: ([0], (0,)) if item[1] == "0" else _key(item[1]))
    affected = False
    for kind, value in ordered:
        order = 1 if value == "0" else compare(version, value)
        if kind == "introduced" and order >= 0:
            affected = True
        elif kind == "fixed" and order >= 0:
            affected = False
        elif kind == "last_affected" and order > 0:
            affected = False
    return affected


def _package_of(purl: str) -> str:
    base = purl.split("?")[0].split("#")[0]
    head, at, _ = base.rpartition("@")
    return urllib.parse.unquote(head if at else base).lower()


def check(components: list[Component], advisory: dict) -> Finding:
    hit, unclear = [], []
    for affected in advisory.get("affected", []):
        package = affected.get("package", {})
        name = package.get("name", "")
        kind = _PURL_TYPES.get(package.get("ecosystem", ""))
        if package.get("purl"):
            wanted = _package_of(package["purl"])
        elif kind:
            wanted = f"pkg:{kind}/{name.replace(':', '/') if kind == 'maven' else name}".lower()
        else:
            wanted = None
        for component in components:
            label = f"{component.name} {component.version or '(ohne Version)'}"
            if wanted is None or not component.purl:
                # No reliable way to identify the package: a name match is only a suspicion.
                if component.name.lower() in (name.lower(), name.split(":")[-1].lower()):
                    unclear.append(label)
                continue
            if _package_of(component.purl) != wanted:
                continue
            if component.version in affected.get("versions", []):
                hit.append(label)
                continue
            results = [None if r.get("type") == "GIT" else _in_range(component.version, r.get("events", []))
                       for r in affected.get("ranges", [])]
            if True in results:
                hit.append(label)
            elif None in results or not component.version:
                unclear.append(label)
    if hit:
        return Finding("betroffen", sorted(set(hit)))
    if unclear:
        return Finding("unklar", sorted(set(unclear)))
    return Finding("nicht gefunden", [])
