# ReleaseProof

**Lokale Demo:** Es gibt keine Nutzerkonten oder Login-UI.
`python demo/run_demo.py` erzeugt synthetische Nachweise und ein eigenes
Demo-Repository unter `out/demo`; die Demo nutzt keine echten Projektdaten. [Details](docs/local-demo.md).

![Datenquellen und Nachweisfluss](docs/overview.svg)

**Einstieg:** [Einführung](INTRODUCTION.md) · [Architekturbild](docs/overview.svg) · [Entwurf](docs/DESIGN.md) · [Positionierung](docs/POSITIONIERUNG.md)

Für jedes Release belegen: welche Anforderung, wer freigegeben hat, welche KI, was es gekostet hat.
Stand: früher Prototyp, Version 0.2.0; die lokale Suite besteht aus 75 Tests (23.12.2026). Noch kein externer Pilot.

Positionierung und offene Belege: [docs/POSITIONIERUNG.md](docs/POSITIONIERUNG.md). Vorführung mit
erfundenen Daten: `python demo/run_demo.py`.

## Die Auditfrage in einem Befehl

„Wer hat die letzte Änderung an der Zahlungslogik freigegeben, und wofür?“

```bash
pip install .
export GITHUB_TOKEN=...
releaseproof audit src/payment --forge github
```

Antwort je Änderung, neueste zuerst: Anforderung, freigebende Person mit Zeitpunkt, Autor und beteiligte KI.
`--limit` bestimmt die Anzahl (Standard 5), `--json` liefert dieselbe Antwort für andere Werkzeuge. Das
Projekt liest das Werkzeug aus dem Remote `origin`; bei selbst betriebenen Servern `--slug` und `--api-url`
angeben. Ohne `--forge` steht dort „nicht abgefragt“, nie „keine“. Umbenannte Dateien verfolgt der Befehl nicht.

## So sieht es aus

![ReleaseProof-Bericht für v1.1.0 mit Anforderung, Freigabe und KI-Vermerk je Änderung](docs/screenshots/bericht.png)

**Der Bericht** zeigt je Änderung Anforderung, Freigabe und KI-Beteiligung. Was nicht abgefragt wurde, steht ausdrücklich dabei.

![ReleaseProof-Demo: Auditfrage, Prüfung und erkannte Manipulation](docs/screenshots/demo.png)

**Die Demo** beantwortet eine Auditfrage, erkennt einen nachträglich veränderten Nachweis und nennt Releases mit einer betroffenen Komponente. Alle Daten sind erfunden.

## Weitere Befehle

```bash
releaseproof gaps --repo . --since 2026-12-01 --out out --forge github --slug owner/name   # GITHUB_TOKEN
releaseproof release --id v1.2.0 --from v1.1.0 --env production --sbom bom.json --sign key --out releaseproof/v1.2.0
releaseproof verify releaseproof/v1.2.0 --allowed-signers signers --identity ci@example.com
releaseproof affected --osv advisory.json

# Token-Verbrauch: auf dem Entwicklerrechner exportieren, beim Release einrechnen
releaseproof usage --repo . --from v1.1.0 --out usage-anna.json
releaseproof release ... --usage usage-anna.json --usage usage-ben.json --prices prices/claude-2026-12-13.json
```

`gaps` schreibt `gaps.html` (offline lesbar, filterbar), `gaps.md`, `evidence.json` und `annex.json`.

Exit-Codes: 0 in Ordnung, 1 Befund (Lücken mit `--fail-on` oder `--fail-on-gaps`, veränderter Nachweis, betroffenes Release), 2 Fehler.
Eine vorhandene Datenbank unter `.nachweis/nachweis.db` wird weiterverwendet, damit die Release-Kette beim Umstieg erhalten bleibt. Neue Datenbanken liegen unter `.releaseproof/releaseproof.db`.

## Woher die Angaben kommen

| Angabe | Quelle |
|---|---|
| Anforderung | SpecLab `factory-spec/v1`, Spec Kit, OpenSpec, Kiro (aus dem Release-Stand), Jira-CSV (`--jira`) |
| Bezug Änderung → Anforderung | Trailer `Spec-Ref:`; IDs wie `SPEC-21` auch bei bloßer Nennung; mit `--forge` auch aus Titel und Text des gemergten Pull/Merge Requests, nur für den Commit, den er erzeugt hat, und gekennzeichnet |
| Testbeleg | Testdatei nennt `SPEC-21#AK-1` (bei Spec Kit auch `001-login#FR-001`) |
| Freigabe der Änderung | GitHub-Review bzw. GitLab-Approval: gemergt, Mensch, nicht Autor |
| Freigabe der Anforderung | `--approvals` (JSON: `ref`, `version`, `by`, `at`). SpecLab liefert die Gate-1-Freigaben unter `GET /api/export/specs/{vid}/approvals` in diesem Format |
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

### Schrittweise einführen

Ein Gate auf alle Lücken blockiert am ersten Tag jede Änderung. Deshalb in dieser Reihenfolge:

1. **Messen:** `gaps` ohne Gate, Bericht im Job-Summary lesen.
2. **Neue Änderungen brauchen eine Anforderung:** Gate im Pull Request, nur für dessen eigene Commits.
   Die Art `requirement` meldet auch genannte Anforderungen ohne erfasste Freigabe; die Freigaben kommen
   aus der Datei in `approvals`.
3. **Freigabe durch eine zweite Person:** `fail-on: approval` nach dem Merge oder vor dem Release. Im offenen
   Pull Request geht das nicht, weil nur gemergte Freigaben zählen.

```yaml
on: pull_request
# Rechte und checkout wie oben
  - uses: Arnold1307/ReleaseProof@main
    with:
      from: ${{ github.event.pull_request.base.sha }}
      fail-on: requirement
      approvals: docs/approvals.json
```

Merges von Dependabot und Renovate weist der Bericht getrennt aus. Das Gate behandelt sie wie jede andere
Änderung, weil sich ein Autorname in Git frei setzen lässt. Wer sie ausnehmen will, tut das im Workflow,
etwa mit `if: github.event.pull_request.user.login != 'dependabot[bot]'`.

Arten: `requirement`, `approval`, `review`, `test`, mit Komma kombinierbar.

### Release-Bundle mit GitHub-Attestation

Bei `command: release` signiert `attest: "true"` die Datei `SHA256SUMS` mit einer GitHub-Artefaktattestation.
Die Attestation bindet alle Dateien des Bundles an den Workflow-Lauf, der sie erzeugt hat. Sie braucht Rechte,
die nur der Aufrufer-Job setzen kann:

```yaml
permissions:
  contents: read
  id-token: write
  attestations: write

steps:
  - uses: actions/checkout@v7
    with:
      fetch-depth: 0
  - uses: Arnold1307/ReleaseProof@main
    with:
      command: release
      release-id: v1.2.0
      environment: production
      attest: "true"
```

Prüfen lässt sich das mit `gh attestation verify releaseproof-out/SHA256SUMS --repo <owner>/<name>`. Die
Attestation belegt, welcher Workflow-Lauf das Bundle erzeugt hat. Sie belegt nicht, dass die Anforderungen
stimmen oder dass ein Build-Artefakt aus diesem Commit stammt.

## Grenzen

- Ein unvollständiger Checkout (shallow clone) ist ein Fehler, weil sonst die falsche Änderung genannt würde.

- Steht die Anforderung nur im Pull/Merge Request, weist der Bericht das aus: Dieser Text ist nach dem Merge noch
  änderbar. Im offenen Pull Request zählen nur die Commits, bei Rebase-Merges nur der letzte Commit.
- Fehlende KI-Vermerke heißen „unbekannt“, nicht „ohne KI“. Trailer sind Selbstauskunft.
- Bei GitHub zählt nur eine Freigabe auf dem letzten Stand des Pull Requests.
- Freigaben der Anforderung kommen aus einer Datei. Ob sie aus den Gate-1-Freigaben oder aus den Review-Freigaben in SpecLab stammen, steht in der Datei nicht. Die Quelle bestimmt, wer sie prüft.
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
- `attestation.intoto.json` ist ein in-toto-Statement (v1): Subjekte sind die Dateien des Bundles mit SHA-256,
  Prädikat ist der Evidenz-Hash. `verify` prüft, dass es zu den Dateien passt. Es ist ein Eigenformat für
  dieses Bundle und keine von GitHub gesigneten Build-Provenienz; die Build-Herkunft eines Artefakts belegt es nicht.
- Die Verkettung braucht eine aufbewahrte Datenbank; in CI ist sie sonst leer.

## Entwickeln

```bash
python -m venv .venv && .venv/bin/pip install -e ".[test]" && .venv/bin/pytest
```

## Mitwirken und Sicherheit

- **`main` ist geschützt.** Nur der Inhaber `Arnold1307` kann dort pushen oder Pull Requests mergen. Force-Push und Löschen von `main` sind für alle gesperrt.
- **Änderungen von anderen** laufen über einen eigenen Branch oder Fork und einen Pull Request. Zuständig für das Review ist laut [CODEOWNERS](.github/CODEOWNERS) der Inhaber.
- **Keine Geheimnisse ins Repo.** `.env`-Dateien und private Schlüssel sind per `.gitignore` ausgeschlossen; Secret Scanning mit Push Protection ist eingeschaltet.
- **Sicherheitslücken** bitte vertraulich melden: [SECURITY.md](SECURITY.md).

## Engineering-Leitfaden und Agenten

- [Engineering- und Spezifikationsleitfaden](docs/engineering-guide.md)
- [Agent-Anweisungen](AGENTS.md)
- [Skills](.agents/skills/) und [Agents](.agents/agents/)
