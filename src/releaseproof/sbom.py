"""Reads CycloneDX or SPDX JSON. Producing an SBOM is left to tools that do it well."""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Component:
    purl: str
    name: str
    version: str


def _cyclonedx(items: list) -> list[Component]:
    found = []
    for item in items:
        found.append(Component(item.get("purl", ""), item.get("name", ""), item.get("version", "")))
        found += _cyclonedx(item.get("components", []))
    return found


def read(path: Path) -> list[Component]:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if data.get("bomFormat") == "CycloneDX":
        return _cyclonedx(data.get("components", []))
    if str(data.get("spdxVersion", "")).startswith("SPDX-"):
        return [
            Component(
                next((r["referenceLocator"] for r in package.get("externalRefs", [])
                      if r.get("referenceType") == "purl"), ""),
                package.get("name", ""), package.get("versionInfo", ""))
            for package in data.get("packages", [])
        ]
    raise ValueError(f"{path}: weder CycloneDX- noch SPDX-JSON")
