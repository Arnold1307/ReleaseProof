# Positionierung (Stand 23.12.2026, Hypothese)

## Dokumentation

[README](../README.md) · [Einführung](../INTRODUCTION.md) · [Architekturbild](overview.svg)

## USP

> **Die Auditfrage zu jeder Codestelle in einem Befehl beantworten: wer hat es freigegeben, wofür, und welche
> KI war beteiligt.** Aus dem vorhandenen Git und den vorhandenen Reviews, ohne Server und ohne Umstellung.

Vorher stand hier „welche Anforderung, wer, welche KI, was es gekostet hat“ je Release. Der Release-Nachweis
bleibt das Ergebnis für Prüfer. Der Einstieg ist jetzt die Frage, die Teams wirklich gestellt bekommen.

**Wie weit das heute stimmt**

- „Jeder Agent“ gilt für die Herkunft (git-ai, Agent Trace, Commit-Trailer). Kosten liest das Werkzeug
  nur aus Claude Code oder aus einer Kostendatei. Für Cursor und Copilot gibt es keine Quelle.
- „Eigene Infrastruktur“ gilt: keine Dienste, keine Datenübertragung außer den Abfragen an die eigene Forge.
- „KI-Herkunft“ und „KI-Kosten“ allein unterscheiden nicht mehr: git-ai beschreibt Anteil und Token-Kosten je
  Pull Request ([README](https://github.com/git-ai-project/git-ai)), und Kosli hat im Mai 2026 Governance für
  KI-gestützte Entwicklung angekündigt ([Meldung](https://www.kosli.com/press/kosli_launches_governance_infrastructure_for_ai_assisted_software_delivery/)).
- Der verbleibende Unterschied ist eine Vermutung: rückwirkend über bestehende Historie, mit Bezug zur
  Anforderung, ohne Server. Kosli sammelt Belege, die Werkzeuge dorthin senden. Das ist keine Marktanalyse.
- Der CRA verlangt nach heutigem Kenntnisstand keine Rückverfolgung bis zur Anforderung. Seit 11.09.2026
  gelten aber die Meldepflichten mit Frühwarnung binnen 24 Stunden
  ([EU-Kommission](https://digital-strategy.ec.europa.eu/en/policies/cra-reporting)). Dafür hilft
  `affected`: welche Releases enthalten die betroffene Komponente? Das ist ein zweiter Einstieg, kein
  Nachweis der CRA-Konformität.

**Zielgruppe:** Leitung Entwicklung oder QA/Compliance bei Herstellern mit Software im Produkt und bei
Zulieferern der Finanzbranche.

## Nutzenargumente und Belege

| Problem | Nutzen | Beleg heute | Offen | Austauschbar? |
|---|---|---|---|---|
| Auditfragen kosten Tage des Suchens | Eine Auditfrage pro Release mit einem Bericht beantworten | `releaseproof audit`: Antwort am eigenen Repo SpecLab in 4,6 s mit GitHub-Abfrage (22.12.2026); Demo; ein Lauf über zwei echte Produktions-Deploys | Zeitersparnis: kein Messwert | Kosli könnte das auch sagen; der Unterschied ist Anforderung plus Person |
| KI-Code rutscht ungeprüft durch | Änderungen ohne Anforderung oder Freigabe sofort sehen | Echte Läufe: 13 von 13, am 22.12.2026 in SpecLab, Prüfstand und company-mcp zusammen 133 von 133 Änderungen seit 01.12. ohne beides (Ein-Personen-Projekte); Freigabe-Erkennung an öffentlichen Pull Requests geprüft, auch veraltete Freigaben; GitHub Action läuft in eigener CI (`Arnold1307/ReleaseProof`) | Kein Lauf in einem Team, das Anforderungen und Reviews nutzt | GitLab teilweise, aber nicht über Werkzeuge hinweg |
| KI-Kosten sind eine Sammelrechnung | Token und Listenpreis je Release sehen, auch ohne Gateway | Echtes Release: rund 9 USD Listenpreis aus lokalen Claude-Code-Protokollen | Nicht die Abo-Rechnung; Zuordnung nur über Zeitfenster; nur Claude Code | Gateway-Anbieter nur für Verkehr über ihr Gateway |

**Kein Problem gelöst, deshalb nicht Teil des Angebots:** Wiki, Chat, Kanban, Lerneinheiten.

## So schließen sich die offenen Belege

**Zeitersparnis messen** (je Gesprächspartner, 30 Minuten):
1. Eine echte Auditfrage der Person wählen, etwa „Wer hat die letzte Änderung an der Zahlungslogik freigegeben, und wofür?“
2. Stoppen, wie lange die Antwort mit den heutigen Mitteln dauert, und ob sie vollständig ist.
3. Dieselbe Frage mit `releaseproof audit <Pfad> --forge github` beantworten.
4. Beide Zeiten notieren. Erst ab drei Messungen eine Zahl verwenden.

**Gesprächsleitfaden** (10 bis 15 Gespräche, nicht verkaufen, zuhören):
1. Wann hat zuletzt jemand gefragt, warum eine Änderung live ging? Was ist dann passiert?
2. Wie belegen Sie heute, dass eine zweite Person geprüft hat?
3. Ändert KI-generierter Code etwas an diesem Ablauf? Wer fragt danach?
4. Was haben Sie dafür schon ausgegeben, an Geld oder Zeit?
5. Würden Sie uns ein Repo für einen Lückenbericht geben? Was müsste dafür erfüllt sein?

**Abbruchkriterium:** Nach 90 Tagen weniger als drei bezahlte Piloten, dann keine Produktentwicklung mehr.

