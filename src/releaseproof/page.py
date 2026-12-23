"""The report as one HTML file: opens offline, loads nothing, prints cleanly.

Commit subjects and names come from outside, so every value goes through ``_e``.
"""

from html import escape

from releaseproof import report
from releaseproof.evidence import Result

_STYLE = """
:root{color-scheme:light dark;--ink:#1b2530;--soft:#566473;--line:#d5dce2;--paper:#fbfcfd;--row:#f1f4f6;
--ok:#0b6b4f;--open:#a63a12;--unknown:#6a5a16}
@media(prefers-color-scheme:dark){:root{--ink:#e4eaef;--soft:#9fadb9;--line:#33404b;--paper:#12181e;--row:#1a222a;
--ok:#5cc7a0;--open:#f29469;--unknown:#d8c26a}}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
main{max-width:76rem;margin:0 auto;padding:2.5rem 1.25rem 4rem}
h1{font-size:1.9rem;line-height:1.2;margin:0 0 .4rem}h2{font-size:1.2rem;margin:2.5rem 0 .75rem}
p{margin:.3rem 0;max-width:46rem}.soft{color:var(--soft)}code{font-family:ui-monospace,Consolas,monospace;font-size:.88em}
.facts{border-top:1px solid var(--line);margin:1.75rem 0 0}
.facts div{display:grid;grid-template-columns:minmax(11rem,18rem) 7rem 1fr;gap:1rem;align-items:center;
padding:.6rem 0;border-bottom:1px solid var(--line)}
.facts dt,.facts dd{margin:0}.facts dd{font-variant-numeric:tabular-nums}
meter{width:100%;height:.8rem}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%}
th,td{text-align:left;vertical-align:top;padding:.55rem .75rem .55rem 0;border-bottom:1px solid var(--line)}
th{font-weight:600;color:var(--soft)}td:first-child{min-width:18rem;overflow-wrap:anywhere}
.ok{color:var(--ok)}.open{color:var(--open);font-weight:600}.unknown{color:var(--unknown)}
label{display:inline-flex;gap:.5rem;align-items:center;min-height:2.75rem;cursor:pointer}
input{width:1.15rem;height:1.15rem}
body:has(#only:checked) tr[data-open='0']{display:none}
details{border-bottom:1px solid var(--line)}summary{cursor:pointer;padding:.7rem 0;font-weight:600}
details p{background:var(--row);padding:.6rem .8rem}li{overflow-wrap:anywhere;margin:.2rem 0}
:focus-visible{outline:3px solid var(--ok);outline-offset:2px}
@media(max-width:40rem){thead{display:none}tr{display:block;padding:.7rem 0;border-bottom:1px solid var(--line)}
td{display:block;border:0;padding:.1rem 0}td[data-label]::before{content:attr(data-label) ": ";color:var(--soft);font-weight:400}
.facts div{grid-template-columns:1fr auto}.facts meter{grid-column:1/-1}}
@media print{label{display:none}main{max-width:none;padding:0}}
"""


def _e(value) -> str:
    return escape(str(value), quote=True)


def _fact(name: str, part: int, whole: int) -> str:
    bar = f'<meter min="0" max="{whole}" value="{part}">{part} von {whole}</meter>' if whole else ""
    return f"<div><dt>{_e(name)}</dt><dd>{part} von {whole}</dd>{bar}</div>"


def _cell(label: str, text: str, state: str) -> str:
    return f'<td data-label="{_e(label)}" class="{state}">{_e(text)}</td>'


def _change(result: Result, change: dict) -> str:
    checked = result.annex["approvals_checked"]
    missing = not change["requirements"] or (checked and not change["approved_by"])
    approved = "ok" if change["approved_by"] else "open" if checked else "unknown"
    return (f'<tr data-open="{int(missing)}"><td>{_e(change["subject"])}<br>'
            f'<span class="soft"><code>{_e(change["commit"][:12])}</code> · {_e(change["committed_at"][:10])} · '
            f'{_e(change["author"])}{" · Update-Bot" if change["update_bot"] else ""}</span></td>'
            + _cell("Anforderung", (", ".join(change["requirements"]) or "keine")
                    + (" (nur im Request)" if change["requirements_from_request"] else ""), "ok" if change["requirements"] else "open")
            + _cell("Freigabe", report.approval(result, change), approved)
            + _cell("KI", report.models(change), "" if change["ai"] else "unknown") + "</tr>")


def _gaps(gaps: list[dict]) -> str:
    out = ""
    for code, heading, remedy in report.KINDS.values():
        found = [gap for gap in gaps if gap["code"] == code]
        if found:
            items = "".join(f"<li>{_e(gap['reason'])}</li>" for gap in found)
            out += (f"<details><summary>{_e(heading)}: {len(found)} offen</summary>"
                    f"<p>Was hilft: {_e(remedy.replace('`', ''))}</p><ul>{items}</ul></details>")
    return out or "<p>Keine Lücken gefunden.</p>"


def html(result: Result, forge_asked: bool) -> str:
    document, annex = result.evidence, result.annex
    release, summary = document["release"], annex["summary"]
    total = summary["changes"]
    gap_report = release["id"] == report.GAP_REPORT
    title = report.GAP_REPORT if gap_report else f"Nachweis {release['id']}"
    where = "" if gap_report else f"Revision {release['revision']} · Umgebung {release['environment']} · "
    facts = _fact("Mit genannter Anforderung", total - summary["without_requirement"], total)
    bots = summary["update_bot_without_requirement"]
    if bots:
        facts += f"<div><dt>Ohne Anforderung, von Update-Bots</dt><dd>{bots}</dd></div>"
    if annex["approvals_checked"]:
        facts += _fact("Freigabe durch zweite Person", total - summary["without_approval"], total)
    else:
        facts += "<div><dt>Freigabe durch zweite Person</dt><dd class=\"unknown\">nicht abgefragt</dd></div>"
    facts += _fact("Mit KI-Vermerk", summary["with_ai_record"], total)
    cost = "nicht erfasst" if summary["cost_eur"] is None else f"{summary['cost_eur']:.2f} EUR"
    facts += f"<div><dt>KI-Kosten laut Kostendatei</dt><dd>{_e(cost)}</dd></div>"
    local = annex.get("local_ai_usage")
    if local and local["cost"] is not None:
        facts += (f"<div><dt>Claude Code, Listenpreis</dt><dd>{local['cost']:.2f} {_e(local['currency'])}</dd>"
                  '<span class="soft">nicht die Abo-Rechnung</span></div>')
    hint = "" if forge_asked else ("<p class=\"unknown\">GitHub oder GitLab wurde nicht abgefragt. "
                                   "Freigaben aus Reviews fehlen deshalb.</p>")
    specs = "".join(
        f"<tr><td>{_e(annex['requirements'][s['ref']])}<br><code>{_e(s['ref'])}</code> v{_e(s['version'])}</td>"
        + _cell("Freigabe", ", ".join(a["by"] for a in s["approvals"]) or "keine", "ok" if s["approvals"] else "open")
        + _cell("Kriterien mit Testbeleg", f"{sum(1 for c in s['criteria'] if c['evidence'])} von {len(s['criteria'])}",
                "ok" if all(c["evidence"] for c in s["criteria"]) else "open") + "</tr>"
        for s in document["specs"])
    if specs:
        specs = ("<h2>Anforderungen</h2><div class=\"wrap\"><table><thead><tr><th>Anforderung</th><th>Freigabe</th>"
                 f"<th>Kriterien mit Testbeleg</th></tr></thead><tbody>{specs}</tbody></table></div>")
    rows = "".join(_change(result, change) for change in reversed(annex["changes"]))
    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(title)}</title><style>{_STYLE}</style></head><body><main>
<h1>{_e(title)}</h1>
<p class="soft">{_e(where)}Stand {_e(release['built_at'])} · Commits <code>{_e(release['commit_range']['from'][:12])}</code>
bis <code>{_e(release['commit_range']['to'][:12])}</code> · erstellt von {_e(release['built_by'])}</p>
{hint}<dl class="facts">{facts}</dl>
<h2>Änderungen ({total})</h2>
<label><input type="checkbox" id="only"> Nur Änderungen mit offener Anforderung oder Freigabe</label>
<div class="wrap"><table><thead><tr><th>Änderung</th><th>Anforderung</th><th>Freigabe</th><th>KI</th></tr></thead>
<tbody>{rows}</tbody></table></div>
{specs}<h2>Lücken ({len(document['gaps'])})</h2>{_gaps(document['gaps'])}
<p class="soft">Ein fehlender KI-Vermerk heißt unbekannt, nicht „ohne KI“.</p>
<p class="soft">Prüfsumme <code>{_e(document['integrity']['hash'])}</code></p>
</main></body></html>
"""
