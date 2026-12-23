# ReleaseProof: Engineering- und Dokumentationsleitfaden

## Zweck und aktueller Stand

ReleaseProof sammelt maschinenlesbare Belege aus lokalen Entwicklungs- und CI-Läufen. README dokumentiert die Herkunft der Angaben, die GitHub Action, Grenzen und Entwicklung. [DESIGN](DESIGN.md) und [Positionierung](POSITIONIERUNG.md) ergänzen den fachlichen Kontext. Belege sind nur so aussagekräftig wie ihr Ursprung; sie sind kein eigenständiger Qualitäts- oder Sicherheitsbeweis.

## Repository-Karte

- [`src/`](../src/) enthält das Python-Paket.
- [`demo/`](../demo/) enthält den isolierten lokalen Demo-Lauf, der synthetische Daten und ein separates Demo-Repository erzeugt.
- [`tests/`](../tests/) enthält automatisierte Prüfungen.
- [`ci/`](../ci/) und [`.github/workflows/`](../.github/workflows/) enthalten CI-/Action-Integration.
- [`docs/`](./) enthält Design, Positionierung, lokalen Demo-Umfang und Übersicht.
- [README](../README.md) und [Introduction](../INTRODUCTION.md) sind die Quelle für unterstützte Befehle und die Interpretation von Ergebnissen.

## Änderungs- und Datenregeln

1. Vor Änderungen prüfen, welche Dateien und Messpunkte den jeweiligen Nachweis erzeugen.
2. Dokumentiere Herkunft, Version, Zeitpunkt und Einschränkungen eines Werts; trenne lokal exportierte Messdaten von Release-/CI-Werten.
3. Tokens oder Kosten sind Messgrößen, keine Qualitätsbewertung. Keine realen Schlüssel, privaten Repo-Inhalte oder personenbezogenen Werte in Fixtures/Beispielen übernehmen.
4. Bei Änderungen an Ausgabeformaten GitHub Action, CLI, Tests und Dokumentation gemeinsam anpassen.
5. Demo-Daten nur aus dem dokumentierten synthetischen Lauf beziehen; keine produktiven Repository-Änderungen für eine Demo ausführen.

## Verifikation

Nutze die Entwicklungshinweise im README und die vorgesehenen Tests. Prüfe, dass ein Nachweis reproduzierbar aus der angegebenen Quelle stammt und keine vertraulichen Inhalte transportiert. Markdown-Links und `git diff --check` vor Abschluss prüfen.

## Git-Historie und Pull Requests

Für freigegebene Historienbereinigungen gilt die lokale
[Checkliste](../.agents/skills/git-historienbereinigung/SKILL.md): Zugangsdaten zuerst
sperren oder rotieren, Referenzen und Sicherungen prüfen und GitHub-PR-Refs gesondert behandeln.
