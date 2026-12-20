# ReleaseProof

**Lokale Demo:** Es gibt keine Nutzerkonten oder Login-UI.
`python demo/run_demo.py` erzeugt synthetische Nachweise und ein eigenes
Demo-Repository unter `out/demo`; die Demo nutzt keine echten Projektdaten und
ist nicht als authentifizierter UI-Screenshot dokumentiert. [Details](docs/local-demo.md).

![Datenquellen und Nachweisfluss](docs/overview.svg)

**Einstieg:** [Einführung](INTRODUCTION.md) · [Architekturbild](docs/overview.svg) · [Entwurf](docs/DESIGN.md) · [Positionierung](docs/POSITIONIERUNG.md)

Für jedes Release belegen: welche Anforderung, wer freigegeben hat, welche KI, was es gekostet hat.
Stand: früher Prototyp. Privates Repo `Arnold1307/ReleaseProof`; die lokale Suite besteht aus 43 Tests (19.12.2026). CI-Lauf 50531722484 unter `Arnold1307/ReleaseProof` war mit 43 Tests und Action-Smoke grün; noch kein externer Pilot.

Positionierung und offene Belege: [docs/POSITIONIERUNG.md](docs/POSITIONIERUNG.md). Vorführung mit
erfundenen Daten: `python demo/run_demo.py`.

```bash
pip install .
releaseproof gaps --repo . --since 2026-12-01 --out out --forge github --slug owner/name   # GITHUB_TOKEN
releaseproof release --id v1.2.0 --from v1.1.0 --env production --sbom bom.json --sign key --out releaseproof/v1.2.0
releaseproof verify releaseproof/v1.2.0 --allowed-signers signers --identity ci@example.com
releaseproof affected --osv advisory.json

# Token-Verbrauch: auf dem Entwicklerrechner exportieren, beim Release einrechnen
releaseproof usage --repo . --from v1.1.0 --out usage-anna.json
releaseproof release ... --usage usage-anna.json --usage usage-ben.json --prices prices/claude-2026-12-13.json
```

Exit-Codes: 0 in Ordnung, 1 Befund (Lücken mit `--fail-on-gaps`, veränderter Nachweis, betroffenes Release), 2 Fehler.
Eine vorhandene Datenbank unter `.nachweis/nachweis.db` wird weiterverwendet, damit die Release-Kette beim Umstieg erhalten bleibt. Neue Datenbanken liegen unter `.releaseproof/releaseproof.db`.

## Woher die Angaben kommen

| Angabe | Quelle |
|---|---|
| Anforderung | SpecLab `factory-spec/v1`, Spec Kit, OpenSpec, Kiro (aus dem Release-Stand), Jira-CSV (`--jira`) |
| Bezug Änderung → Anforderung | Trailer `Spec-Ref:`; IDs wie `SPEC-21` auch bei bloßer Nennung |
| Testbeleg | Testdatei nennt `SPEC-21#AK-1` (bei Spec Kit auch `001-login#FR-001`) |
| Freigabe der Änderung | GitHub-Review bzw. GitLab-Approval: gemergt, Mensch, nicht Autor |
| Freigabe der Anforderung | `--approvals` (JSON: `ref`, `version`, `by`, `at`) |
| KI-Herkunft | git-ai (`refs/notes/ai`), Agent Trace (`--traces`), Commit-Trailer |
| Kosten | `--costs` (JSON wie `ai_usage` in `sdlc-evidence/v1`), z. B. aus einem Gateway |
| Token ohne Gateway | Claude-Code-Protokolle (`--usage` oder `--claude-logs`), Preise aus `--prices` |
| Komponenten | CycloneDX oder SPDX (`--sbom`), erzeugt z. B. mit syft |

## GitHub Action

Minimaler Workflow-Aufruf (für PR- und Review-Abfragen über `github.token` ist `pull-requests: read` nötig):

```yaml
permissions:
  contents: read
  pull-requests: read

steps:
  - uses: actions/checkout@v7
    with:
      fetch-depth: 0
  - uses: Arnold1307/ReleaseProof@main
    with:
      command: gaps
      fail-on-gaps: "false"
```

## Grenzen

- Fehlende KI-Vermerke heißen „unbekannt“, nicht „ohne KI“. Trailer sind Selbstauskunft.
- Bei GitHub zählt nur eine Freigabe auf dem letzten Stand des Pull Requests.
- Die Kostendatei muss zum Zeitraum des Releases passen, sonst zählt ein Eintrag doppelt.
- Die Prüfsumme der SpecLab-Spec wird übernommen, nicht nachgerechnet.
- Versionsvergleich nur für punktierte Versionen; alles andere ergibt „unklar“.
- Token aus Claude Code: alle Sitzungen im Repo und seinen Worktrees zwischen den Commits, entfernte
  Worktrees per `--also`. Listenpreis, nicht Abo-Rechnung. Das Protokollformat ist keine zugesagte
  Schnittstelle, und alte Protokolle werden gelöscht: je Release exportieren. Exportiert werden nur
  Kennung, Zeit, Modell und Token-Zahlen, keine Inhalte.
- Fast Mode, US-Inferenz und Websuche haben eigene Preise; ohne passenden Eintrag bleiben sie außen vor
  (US-Aufschlag und Websuche werden gar nicht berechnet).
- Ohne `--sign` belegt ein Nachweis Unverändertheit, nicht Herkunft.
- Die Verkettung braucht eine aufbewahrte Datenbank; in CI ist sie sonst leer.

## Entwickeln

```bash
python -m venv .venv && .venv/bin/pip install -e ".[test]" && .venv/bin/pytest
```

## Engineering-Leitfaden und Agenten

- [Engineering- und Spezifikationsleitfaden](docs/engineering-guide.md)
- [Agent-Anweisungen](AGENTS.md)
- [Skills](.agents/skills/) und [Agents](.agents/agents/)
