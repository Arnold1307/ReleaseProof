---
name: releaseproof-ki-kosten
description: "KI-Nutzung und Preise in ReleaseProof pflegen – Preisdatei, neues Modell, Cache- oder Staffelpreis, Token-Export, Kosten je Anforderung."
---

# KI-Kosten

- Preise liegen datiert unter `prices/`. Eine Preisänderung ist eine **neue Datei** mit neuem Datum, damit alte Nachweise nachrechenbar bleiben.
- Preise aus der aktuellen Preisseite des Anbieters übernehmen und die Quelle in der Datei nennen, nicht aus dem Gedächtnis.
- Unbekanntes Modell oder unbekannter Modus: Token zeigen, Preis offen lassen.
- Jede Antwort zählt einmal, nur im gewählten Repo und Zeitraum.
- Kosten ohne passende Anforderung werden gemeldet und nicht verworfen.
- Schweigen über KI heißt „unbekannt“, nicht „ohne KI“.

Fertig, wenn ein von Hand gerechnetes Beispiel in `tests/test_usage.py` stimmt.
