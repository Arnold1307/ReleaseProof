# Positionierung (Stand 14.12.2026, Hypothese)

## Dokumentation

[README](../README.md) · [Einführung](../INTRODUCTION.md) · [Architekturbild](overview.svg)

## USP

> Für jedes Release belegen: welche Anforderung, wer freigegeben hat, welche KI, was es gekostet hat.
> Mit jedem Coding-Agenten, in deiner eigenen Infrastruktur.

**Wie weit das heute stimmt**

- „Jeder Agent“ gilt für die Herkunft (git-ai, Agent Trace, Commit-Trailer). Kosten liest das Werkzeug
  nur aus Claude Code oder aus einer Kostendatei. Für Cursor und Copilot gibt es keine Quelle.
- „Eigene Infrastruktur“ gilt: keine Dienste, keine Datenübertragung außer den Abfragen an die eigene Forge.
- Die Kombination aus Anforderung, Person und Kosten ist bei GitLab und Kosli nicht beschrieben
  gefunden worden. Das ist keine Marktanalyse, und der Vorsprung kann schnell verschwinden.
- Der CRA verlangt nach heutigem Kenntnisstand keine Rückverfolgung bis zur Anforderung.

**Zielgruppe:** Leitung Entwicklung oder QA/Compliance bei Herstellern mit Software im Produkt und bei
Zulieferern der Finanzbranche.

## Nutzenargumente und Belege

| Problem | Nutzen | Beleg heute | Offen | Austauschbar? |
|---|---|---|---|---|
| Auditfragen kosten Tage des Suchens | Eine Auditfrage pro Release mit einem Bericht beantworten | Demo (`demo/run_demo.py`), ein Lauf über zwei echte Produktions-Deploys | Zeitersparnis: kein Messwert | Kosli könnte das auch sagen; der Unterschied ist Anforderung plus Person |
| KI-Code rutscht ungeprüft durch | Änderungen ohne Anforderung oder Freigabe sofort sehen | Echter Lauf: 13 von 13 Änderungen ohne beides; Freigabe-Erkennung an öffentlichen Pull Requests geprüft, auch veraltete Freigaben; GitHub Action läuft in eigener CI (`Arnold1307/ReleaseProof`) | Kein Lauf in einem Team, das Anforderungen und Reviews nutzt | GitLab teilweise, aber nicht über Werkzeuge hinweg |
| KI-Kosten sind eine Sammelrechnung | Token und Listenpreis je Release sehen, auch ohne Gateway | Echtes Release: rund 9 USD Listenpreis aus lokalen Claude-Code-Protokollen | Nicht die Abo-Rechnung; Zuordnung nur über Zeitfenster; nur Claude Code | Gateway-Anbieter nur für Verkehr über ihr Gateway |

**Kein Problem gelöst, deshalb nicht Teil des Angebots:** Wiki, Chat, Kanban, Lerneinheiten.

## So schließen sich die offenen Belege

**Zeitersparnis messen** (je Gesprächspartner, 30 Minuten):
1. Eine echte Auditfrage der Person wählen, etwa „Wer hat die letzte Änderung an der Zahlungslogik freigegeben, und wofür?“
2. Stoppen, wie lange die Antwort mit den heutigen Mitteln dauert, und ob sie vollständig ist.
3. `releaseproof gaps` über dasselbe Repo laufen lassen und dieselbe Frage damit beantworten.
4. Beide Zeiten notieren. Erst ab drei Messungen eine Zahl verwenden.

**Gesprächsleitfaden** (10 bis 15 Gespräche, nicht verkaufen, zuhören):
1. Wann hat zuletzt jemand gefragt, warum eine Änderung live ging? Was ist dann passiert?
2. Wie belegen Sie heute, dass eine zweite Person geprüft hat?
3. Ändert KI-generierter Code etwas an diesem Ablauf? Wer fragt danach?
4. Was haben Sie dafür schon ausgegeben, an Geld oder Zeit?
5. Würden Sie uns ein Repo für einen Lückenbericht geben? Was müsste dafür erfüllt sein?

**Abbruchkriterium:** Nach 90 Tagen weniger als drei bezahlte Piloten, dann keine Produktentwicklung mehr.

