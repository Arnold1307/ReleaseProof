# Entwurf (14.12.2026, Stand 23.12.2026)

## Dokumentation

[README](../README.md) · [Einführung](../INTRODUCTION.md) · [Architekturbild](overview.svg)

## Zweck
Für jedes Release belegen: welche Anforderung, wer freigegeben hat, welche KI, was es gekostet hat.
Einstieg ist der Lückenbericht über ein bestehendes Repo, ohne dass das Team etwas umstellt.

## Entscheidungen
- Ein Paket, klar getrennte Module, eine SQLite-Datei. Keine Dienste, keine Laufzeit-Abhängigkeiten.
- Auslieferung als GitHub Action und GitLab-Job.
- Ausgabeformat ist `sdlc-evidence/v1` (sdlc-contracts 2.2.0), unverändert. Was das Schema nicht
  kennt (KI-Herkunft, Anforderungsbezug je Änderung), steht in `annex.json`.
- Eigenständiges Python-Paket ohne Code-Übernahme aus company-mcp.
- Privates Repo `Arnold1307/ReleaseProof` mit GitHub-Actions-CI (`.github/workflows/ci.yml`: `pytest`, `demo/run_demo.py` und `action-smoke` mit `pull-requests: read`).

## Regeln, die nicht aufgeweicht werden
- Fehlende Information heißt "unbekannt" oder Lücke, nie "in Ordnung".
- Trailer werden nach dem Vertrag `docs/trailer-v1.md` aus sdlc-contracts gelesen. Anforderungen aus dem Pull Request zählen nur für den Commit, den er erzeugt hat, und sind gekennzeichnet.
- Freigabe zählt nur aus der Forge: Mensch, nicht Autor, auf dem letzten Stand. Commit-Trailer
  sind Selbstauskunft und zählen nur mit `--trust-trailers`.
- Kosten nur aus einer Kostendatei oder aus gemessenen Token mal hinterlegtem Listenpreis, nie geschätzt.
  Unbekannte Modelle bleiben ohne Preis. Protokoll-Inhalte werden nie gelesen oder exportiert.
- Anforderungen aus einem Pull/Merge Request zählen nur für den Commit, der daraus entstand, und nur wenn die Commits
  keine nennen. Sie bleiben als `requirements_from_request` erkennbar, weil der Text nachträglich änderbar ist.
- Eine nicht abgefragte Quelle heißt „nicht abgefragt“, nicht „keine“. Unvollständige Historie ist ein Fehler.
- Texte aus Commits werden im HTML-Bericht immer maskiert; der Bericht lädt nichts nach.
- Ohne Signatur belegt ein Nachweis Unverändertheit, nicht Herkunft.
