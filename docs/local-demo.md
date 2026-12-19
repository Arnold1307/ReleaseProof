# ReleaseProof: lokale Demo

Architektur, Nachweisgrenzen und Änderungsregeln: [Engineering-Leitfaden](engineering-guide.md).

Die Demo nutzt ausschließlich erfundene Daten und erstellt ein eigenes
Demo-Repository unter `out/demo`:

```bash
python demo/run_demo.py
```

Es gibt keine Benutzerkonten oder Login-Oberfläche; die generierten Belege
sind nicht authentifiziert. Beim erneuten Lauf wird ein bereits vorhandener,
mit `.demo` markierter Demo-Ordner unter `out/demo` ersetzt. Andere Ordner
werden nicht als Demo behandelt.

![Nachweisfluss](overview.svg)

Weitere Grenzen und Auswertung: [README](../README.md) und
[INTRODUCTION](../INTRODUCTION.md).
