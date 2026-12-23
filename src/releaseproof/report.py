"""Renders the same result for people: Markdown for the gap report, PDF for the release."""

import textwrap

from releaseproof.evidence import Result

GAP_REPORT = "Lückenbericht"

# Name on the command line -> code in sdlc-evidence/v1, heading, what helps.
KINDS = {
    "requirement": ("SPEC_WITHOUT_APPROVAL", "Anforderung",
                    "`Spec-Ref: <Kennung>` in die Commit-Nachricht schreiben und die Freigabe der Anforderung "
                    "mit `--approvals` übergeben."),
    "approval": ("MERGE_WITHOUT_HUMAN_APPROVAL", "Freigabe",
                 "Branch-Schutz mit mindestens einem Review einschalten und veraltete Freigaben bei neuem Push "
                 "verwerfen. Freigaben mit `--forge` abfragen."),
    "review": ("MERGE_WITHOUT_REVIEW_REPORT", "Review-Bericht",
               "Nur nötig, wenn ihr maschinelle Review-Berichte nutzt: mit `--reviews` übergeben."),
    "test": ("CRITERION_WITHOUT_EVIDENCE", "Testbeleg",
             "Im Test die Kennung nennen, zum Beispiel als Kommentar `SPEC-21#AK-1`."),
}


def _share(part: int, whole: int) -> str:
    return f"{part} von {whole}"


def bots(summary: dict) -> str:
    count = summary["update_bot_without_requirement"]
    return f", davon {count} von Update-Bots (Dependabot, Renovate)" if count else ""


def models(change: dict) -> str:
    return ", ".join(sorted({p["model"] if p["model"].startswith(p["tool"]) else f"{p['tool']} ({p['model']})"
                             for p in change["ai"]})) or "unbekannt"


def approval(result: Result, change: dict) -> str:
    return change["approved_by"] or ("keine" if result.annex["approvals_checked"] else "nicht abgefragt")


def _gaps(gaps: list[dict]) -> list[str]:
    out = []
    for code, heading, remedy in KINDS.values():
        found = [gap for gap in gaps if gap["code"] == code]
        if found:
            out += ["", f"### {heading} ({len(found)})", f"Was hilft: {remedy}", ""]
            out += [f"- {gap['reason']}" for gap in found]
    return out


def audit(result: Result, path: str) -> list[str]:
    """Answers 'who approved the last changes here, and what for?', newest first."""
    changes = list(reversed(result.annex["changes"]))
    titles = result.annex["requirements"]
    head = result.evidence["release"]["commit_range"]["to"][:12]
    if not changes:
        return [f"{path}: keine Änderung im gewählten Zeitraum (Stand {head})"]
    out = [f"{path}: {len(changes)} Änderung{'en' if len(changes) > 1 else ''}, neueste zuerst (Stand {head})"]
    for change in changes:
        why = ", ".join(f"{ref} {titles[ref]}" if titles[ref] != ref else ref for ref in change["requirements"])
        if change["requirements_from_request"]:
            why += " (nur im Pull/Merge Request genannt)"
        when = f" am {change['approved_at']}" if change["approved_at"] else ""
        out += ["", f"{change['committed_at'][:10]}  {change['subject']}  ({change['commit'][:12]})",
                f"  Anforderung: {why or 'keine genannt'}",
                f"  Freigabe:    {approval(result, change)}{when}",
                f"  Autor:       {change['author']}",
                f"  KI:          {models(change)}"]
    if not result.annex["approvals_checked"]:
        out += ["", "Freigaben wurden nicht abgefragt. Mit --forge github oder --forge gitlab nachholen."]
    return out


def _usage(local: dict | None) -> list[str]:
    if local is None:
        return []
    out = ["", "## KI-Nutzung laut lokalen Claude-Code-Protokollen",
           "Alle Sitzungen in diesem Repository zwischen den beiden Commits, nicht nur die für dieses Release."]
    if not local["models"]:
        return out + ["- keine Einträge im Zeitraum gefunden; das heißt nicht, dass keine KI beteiligt war"]
    for name, used in sorted(local["models"].items()):
        cost = "ohne Preis" if used["cost"] is None else f"{used['cost']:.2f} {local['currency']}"
        out.append(f"- {name}: {used['answers']} Antworten, Eingabe {used['input']}, Cache gelesen "
                   f"{used['cache_read']}, Cache geschrieben {used['cache_write_5m'] + used['cache_write_1h']}, "
                   f"Ausgabe {used['output']} Tokens: {cost}")
    if local["cost"] is not None:
        out.append(f"- Listenpreis-Äquivalent: {local['cost']:.2f} {local['currency']}. Das ist nicht die "
                   f"Abo-Rechnung. Preise: {local['price_source']}")
    if local["unpriced"]:
        out.append(f"- Nicht in der Summe, weil kein Preis hinterlegt ist: {', '.join(local['unpriced'])}")
    return out


def lines(result: Result, forge_asked: bool) -> list[str]:
    document, summary = result.evidence, result.annex["summary"]
    release = document["release"]
    total = summary["changes"]
    gap_report = release["id"] == GAP_REPORT
    where = "" if gap_report else f"Umgebung: {release['environment']} · "
    out = [
        f"# {GAP_REPORT}" if gap_report else f"# Nachweis {release['id']} (Revision {release['revision']})",
        "",
        f"Stand: {release['built_at']} · {where}erstellt von {release['built_by']}",
        f"Commits: {release['commit_range']['from'][:12]} bis {release['commit_range']['to'][:12]}",
        f"Status: {'vollständig' if document['status'] == 'complete' else 'mit Lücken'}",
        "",
        "## Zusammenfassung",
        f"- Änderungen: {total}",
        f"- Ohne Anforderung: {_share(summary['without_requirement'], total)}{bots(summary)}",
        "- Ohne Freigabe durch eine zweite Person: " + (
            _share(summary["without_approval"], total) if result.annex["approvals_checked"] else "nicht abgefragt"),
        f"- Mit KI-Vermerk: {_share(summary['with_ai_record'], total)}; bei den übrigen ist es unbekannt",
        "- KI-Kosten laut Kostendatei: " + ("nicht erfasst" if summary["cost_eur"] is None else f"{summary['cost_eur']:.2f} EUR"),
    ]
    if summary["cost_entries_unassigned"]:
        out.append(f"- Kosteneinträge ohne passende Anforderung, nicht mitgezählt: {summary['cost_entries_unassigned']}")
    if not forge_asked:
        out.append("- Hinweis: GitHub/GitLab wurde nicht abgefragt, Freigaben aus Reviews fehlen deshalb.")
    out += _usage(result.annex.get("local_ai_usage"))
    out += ["", "## Änderungen"]
    for change in result.annex["changes"]:
        ai = models(change)
        out += [
            f"- {change['commit'][:12]} {change['subject']}",
            f"  Anforderung: {', '.join(change['requirements']) or 'keine'} · "
            f"Freigabe: {approval(result, change)} · KI: {ai}",
        ]
    if document["specs"]:
        out += ["", "## Anforderungen"]
        for spec in document["specs"]:
            proven = sum(1 for c in spec["criteria"] if c["evidence"])
            by = ", ".join(a["by"] for a in spec["approvals"]) or "keine"
            out.append(f"- {spec['ref']} v{spec['version']}: Freigabe {by}; "
                       f"Testbeleg für {_share(proven, len(spec['criteria']))} Kriterien")
    out += ["", f"## Lücken ({len(document['gaps'])})"]
    out += _gaps(document["gaps"]) or ["- keine"]
    out += ["", f"Prüfsumme: {document['integrity']['hash']}"]
    return out


def markdown(result: Result, forge_asked: bool) -> str:
    return "\n".join(lines(result, forge_asked)) + "\n"


def pdf(text: list[str]) -> bytes:
    """A plain text PDF, A4, Courier. No dependency, and the content stays searchable."""
    wrapped: list[str] = []
    for line in text:
        indent = " " * (len(line) - len(line.lstrip()) + (2 if line.lstrip().startswith("-") else 0))
        wrapped += textwrap.wrap(line, 90, subsequent_indent=indent) or [""]
    pages = [wrapped[i:i + 62] for i in range(0, len(wrapped), 62)]

    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>"]
    kids = []
    for page in pages:
        body = b"BT /F1 9 Tf 12 TL 50 800 Td\n"
        for line in page:
            raw = line.encode("cp1252", errors="replace")
            raw = raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
            body += b"(" + raw + b") Tj T*\n"
        body += b"ET"
        objects.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(body), body))
        objects.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                       b"/Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % len(objects))
        kids.append(len(objects))
    objects[1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (
        len(kids), b" ".join(b"%d 0 R" % k for k in kids))

    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, content in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, content)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)
