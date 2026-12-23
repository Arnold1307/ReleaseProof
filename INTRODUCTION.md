# Einstieg in ReleaseProof

`releaseproof` ist ein frühes Python-CLI und eine GitHub Action für
Lückenberichte und Release-Nachweise. Es verbindet vorhandene Anforderungen,
Änderungen, Reviews, KI-Herkunft, Kosten und gegebenenfalls eine SBOM.

![Quellen und Ergebnisse](docs/overview.svg)

## Erster Lauf

Voraussetzungen: Python **3.11 oder neuer** und Git. Die Demo nutzt erfundene
Daten und erzeugt ein eigenes Demo-Repository in `out/demo`. Ein dort bereits
vorhandener, mit `.demo` markierter Demo-Ordner wird beim erneuten Lauf gelöscht
und neu erzeugt; andere bestehende Ordner werden nicht gelöscht.

```powershell
python demo/run_demo.py
```

Für die CLI im eigenen Repository `python -m pip install .` ausführen und die
Beispiele im [README](README.md) verwenden. Forge-Abfragen benötigen Zugriff
und einen passenden Token; die GitHub Action benötigt einen vollständigen
Checkout und für Reviews `pull-requests: read`. Zum Entwickeln siehe
[pyproject.toml](pyproject.toml) und den Testabschnitt im README.

Erste sinnvolle Frage im eigenen Repo: `releaseproof audit <Pfad> --forge github`.

## Ergebnisse richtig lesen

Ein Lückenbericht ist kein Freigabeersatz. Fehlende KI-Herkunft bleibt
unbekannt; Kosten aus lokalen Claude-Code-Protokollen sind Listenpreise, keine
Abrechnung. Ohne Signatur belegt ein Nachweis Unverändertheit, nicht Herkunft.
Die SQLite-Datenbank muss für die Verkettung zwischen Läufen erhalten bleiben.
Weitere Einschränkungen stehen im [README](README.md#grenzen).

## Dokumentation

[README](README.md) · [Architekturbild](docs/overview.svg) ·
[Entwurf](docs/DESIGN.md) · [Positionierung und offene Belege](docs/POSITIONIERUNG.md) ·
[Action-Konfiguration](action.yml)

## Lokale Demo

`python demo/run_demo.py` erzeugt synthetische Nachweise und ein isoliertes
Demo-Repository; Anmeldung ist nicht vorgesehen. Die Daten und das
Wiederholungsverhalten sind unter [docs/local-demo.md](docs/local-demo.md)
beschrieben.

## Engineering-Leitfaden und Agenten

- [Engineering- und Spezifikationsleitfaden](docs/engineering-guide.md)
- [Agent-Anweisungen](AGENTS.md)
- [Skills](.agents/skills/) und [Agents](.agents/agents/)
