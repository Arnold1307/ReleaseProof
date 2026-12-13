---
format: factory-spec/v1
ref: 'SPEC-21'
title: 'Bestellungen exportieren'
version: 3
state: approved
checksum: sha256:b8a4517f6353a6676bbc37e9a9987f06f8336b92c9f52edf898c7f960f55bd4a
---

## Ziel

Fachkräfte können Bestellungen für einen Zeitraum als CSV exportieren.

## Nicht-Ziele

- Keine Excel-Datei (XLSX) in dieser Version
- Kein Export gelöschter Bestellungen
- Keine Änderung am Bestellprozess

## Akzeptanzkriterien

### AK-1

- **Gegeben** ein angemeldeter Fachkraft-Benutzer mit Lesezugriff auf Bestellungen
- **Wenn** er einen Zeitraum wählt und „Exportieren“ auslöst
- **Dann** erhält er eine CSV-Datei mit allen Bestellungen dieses Zeitraums
- **Kritisch** ja

### AK-2

- **Gegeben** ein Zeitraum ohne Bestellungen
- **Wenn** der Export ausgelöst wird
- **Dann** enthält die Datei nur die Kopfzeile

### AK-3

- **Gegeben** ein Benutzer ohne Lesezugriff
- **Wenn** er den Export-Endpunkt aufruft
- **Dann** antwortet das System mit 403 und exportiert nichts

## Hintergrund

### SpecLab-Metadaten

- Spec-Version-ID: 9001
- SpecLab-Status: APPROVED

### Warum

> Die Buchhaltung exportiert Bestellungen bisher manuell aus der Oberfläche.

### Design

> Export als synchroner Download, Obergrenze 10 000 Zeilen.

### Anforderungen und Quellen

#### CSV-Export

- Requirement-Key: REQ-7
- Quellen: Ticket OPS-12
- Abhängig von: REQ-3

> Der Export nutzt dieselben Filter wie die Bestellliste.

### Annahmen

- Die Bestelldaten liegen vollständig in der Datenbank vor.

### Entscheidungen

- [accepted] Format: CSV mit Semikolon als Trenner.

### Glossar

Keine.

### Standards

Keine.

### Ticket-Plan (SpecLab-Snapshot)

Der factory-spec/v1-Importer übernimmt diesen Hintergrundabschnitt nicht in seine Spec-Daten.

#### CSV-Export

- Requirement-Key: REQ-7
- Aktion: create
- Szenarien: Export mit Zeitraum, Leerer Zeitraum
- Ticket: OPS-31
