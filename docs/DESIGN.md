# Entwurf (13.12.2026)

## Zweck
Für jedes Release belegen: welche Anforderung, wer freigegeben hat, welche KI, was es gekostet hat.
Einstieg ist der Lückenbericht über ein bestehendes Repo, ohne dass das Team etwas umstellt.

## Entscheidungen
- Ein Paket, klar getrennte Module, eine SQLite-Datei. Keine Dienste, keine Laufzeit-Abhängigkeiten.
- Auslieferung als GitHub Action und GitLab-Job.
- Ausgabeformat ist `sdlc-evidence/v1` (sdlc-contracts 2.2.0), unverändert. Was das Schema nicht
  kennt (KI-Herkunft, Anforderungsbezug je Änderung), steht in `annex.json`.
- Kein Code aus company-mcp (Rechte ungeklärt).

## Regeln, die nicht aufgeweicht werden
- Fehlende Information heißt "unbekannt" oder Lücke, nie "in Ordnung".
- Freigabe zählt nur aus der Forge: Mensch, nicht Autor, auf dem letzten Stand. Commit-Trailer
  sind Selbstauskunft und zählen nur mit `--trust-trailers`.
- Kosten nur aus einer Kostendatei oder aus gemessenen Token mal hinterlegtem Listenpreis, nie geschätzt.
  Unbekannte Modelle bleiben ohne Preis. Protokoll-Inhalte werden nie gelesen oder exportiert.
- Ohne Signatur belegt ein Nachweis Unverändertheit, nicht Herkunft.
