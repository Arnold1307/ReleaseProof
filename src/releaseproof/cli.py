"""Command line. Exit codes: 0 fine, 1 finding (gaps, tampering, affected), 2 error."""

import argparse
import json
import os
import sys
from pathlib import Path

from releaseproof import evidence, forge, integrity, page, report, requirements, sbom, usage, vuln
from releaseproof.gitrepo import Git, GitError
from releaseproof.store import Store


def _default_database() -> Path:
    current = Path(".releaseproof/releaseproof.db")
    legacy = Path(".nachweis/nachweis.db")
    return legacy if legacy.is_file() and not current.exists() else current


def _kinds(text: str) -> list[str]:
    kinds = [kind.strip() for kind in text.split(",") if kind.strip()]
    unknown = [kind for kind in kinds if kind not in report.KINDS]
    if unknown or not kinds:
        raise argparse.ArgumentTypeError(f"erlaubt sind {', '.join(report.KINDS)}")
    return kinds


def _positive(text: str) -> int:
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError("eine ganze Zahl ab 1")
    return int(text)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="releaseproof", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    source = argparse.ArgumentParser(add_help=False)
    source.add_argument("--repo", default=".", type=Path)
    source.add_argument("--from", dest="start", help="Stand des vorigen Releases (ausschließlich)")
    source.add_argument("--to", default="HEAD")
    source.add_argument("--since", help="nur Änderungen ab diesem Datum")
    source.add_argument("--forge", choices=["github", "gitlab"], help="Freigaben dort abfragen")
    source.add_argument("--slug", help="owner/name bzw. Gruppe/Projekt; Standard: aus dem Remote origin")
    source.add_argument("--api-url")
    source.add_argument("--trust-trailers", action="store_true",
                        help="Approved-by/Reviewed-by aus Commits als Freigabe zählen (Selbstauskunft)")
    source.add_argument("--jira", type=Path, help="CSV-Export aus Jira")
    source.add_argument("--approvals", type=Path, help="JSON mit Freigaben der Anforderungen")
    source.add_argument("--traces", type=Path, help="Agent-Trace-Datei oder -Ordner")

    shared = argparse.ArgumentParser(add_help=False, parents=[source])
    shared.add_argument("--out", required=True, type=Path)
    shared.add_argument("--reviews", type=Path, help="JSON: Merge-Commit -> Review-Bericht")
    shared.add_argument("--costs", type=Path, help="JSON-Liste der KI-Nutzung mit Kosten")
    shared.add_argument("--usage", type=Path, action="append", default=[],
                        help="Export aus 'releaseproof usage', mehrfach für mehrere Entwickler")
    shared.add_argument("--claude-logs", type=Path, help="Claude-Code-Protokolle direkt lesen (~/.claude/projects)")
    shared.add_argument("--also", type=Path, action="append", default=[],
                        help="weiterer Arbeitsordner, z. B. ein entfernter Worktree")
    shared.add_argument("--prices", type=Path, help="Listenpreise je Modell (JSON)")
    shared.add_argument("--built-by", default=os.environ.get("GITHUB_ACTOR")
                        or os.environ.get("GITLAB_USER_LOGIN") or "lokal")

    gaps = commands.add_parser("gaps", parents=[shared], help="Lückenbericht für ein bestehendes Repo")
    gaps.add_argument("--fail-on-gaps", action="store_true", help="bei jeder Lücke Exit-Code 1")
    gaps.add_argument("--fail-on", type=_kinds, default=[], metavar="ART[,ART]",
                      help=f"nur bei diesen Lücken Exit-Code 1: {', '.join(report.KINDS)}")

    audit = commands.add_parser("audit", parents=[source], help="Wer hat die letzten Änderungen hier freigegeben, und wofür?")
    audit.add_argument("path", help="Datei oder Ordner im Repo")
    audit.add_argument("--limit", type=_positive, default=5, help="Anzahl Änderungen, neueste zuerst (Standard: 5)")
    audit.add_argument("--json", action="store_true")

    release = commands.add_parser("release", parents=[shared], help="Nachweis für ein Release erzeugen")
    release.add_argument("--id", required=True)
    release.add_argument("--env", required=True, choices=["simulated", "staging", "production"])
    release.add_argument("--sbom", type=Path)
    release.add_argument("--db", default=_default_database(), type=Path)
    release.add_argument("--sign", type=Path, help="privater SSH-Schlüssel")

    export = commands.add_parser("usage", help="Token-Verbrauch auf diesem Rechner exportieren (ohne Inhalte)")
    export.add_argument("--repo", default=".", type=Path)
    export.add_argument("--from", dest="start")
    export.add_argument("--to", default="HEAD")
    export.add_argument("--claude-logs", type=Path, default=Path.home() / ".claude" / "projects")
    export.add_argument("--also", type=Path, action="append", default=[],
                        help="weiterer Arbeitsordner, z. B. ein entfernter Worktree")
    export.add_argument("--out", required=True, type=Path)

    verify = commands.add_parser("verify", help="Nachweis offline prüfen")
    verify.add_argument("directory", type=Path)
    verify.add_argument("--allowed-signers", type=Path)
    verify.add_argument("--identity")

    affected = commands.add_parser("affected", help="Welche Releases trifft eine Schwachstelle?")
    affected.add_argument("--db", default=_default_database(), type=Path)
    affected.add_argument("--osv", required=True, type=Path, help="Advisory im OSV-Format")
    return parser


def _forge(args):
    if not args.forge:
        return None
    variable = "GITHUB_TOKEN" if args.forge == "github" else "GITLAB_TOKEN"
    token = os.environ.get(variable)
    known = forge.from_remote(Git(args.repo).remote() or "")
    slug = args.slug or (known[1] if known and known[0] == args.forge else None)
    if not token or not slug:
        raise ValueError(f"--forge {args.forge} braucht --slug und die Umgebungsvariable {variable}")
    client = forge.GitHub if args.forge == "github" else forge.GitLab
    return client(slug, token, **({"api": args.api_url} if args.api_url else {}))


def _json(path: Path | None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path else None


def _dump(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _collect(args) -> list[dict]:
    """Usage in this repository and its worktrees between the two commits."""
    git = Git(args.repo)
    return usage.collect(args.claude_logs, git.worktrees() + args.also,
                         git.committed_at(args.start) if args.start else None, git.committed_at(args.to))


def _local_usage(args) -> dict | None:
    if not args.usage and not args.claude_logs:
        return None
    groups = [_json(path) for path in args.usage]
    if args.claude_logs:
        groups.append(_collect(args))
    return usage.summarise(usage.merge(*groups), _json(args.prices))


def _export(args) -> int:
    records = _collect(args)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(_dump(records))
    print(f"{len(records)} Antworten -> {args.out}")
    return 0


def _build(args, **extra) -> evidence.Result:
    return evidence.build(
        Git(args.repo), args.start, args.to, built_by=args.built_by, since=args.since, forge=_forge(args),
        trust_trailers=args.trust_trailers, jira=args.jira, approvals=args.approvals,
        reviews=_json(args.reviews), costs=_json(args.costs), traces=args.traces,
        local_usage=_local_usage(args), **extra)


def _gaps(args) -> int:
    if "approval" in args.fail_on and not args.forge and not args.trust_trailers:
        raise ValueError("--fail-on approval braucht --forge, sonst ist jede Freigabe unbekannt")
    result = _build(args, release_id=report.GAP_REPORT, environment="simulated")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "gaps.md").write_text(report.markdown(result, bool(args.forge)), encoding="utf-8")
    (args.out / "gaps.html").write_text(page.html(result, bool(args.forge)), encoding="utf-8")
    (args.out / "evidence.json").write_bytes(_dump(result.evidence))
    (args.out / "annex.json").write_bytes(_dump(result.annex))
    summary = result.annex["summary"]
    approvals = (f"{summary['without_approval']} ohne Freigabe" if result.annex["approvals_checked"]
                 else "Freigaben nicht abgefragt")
    print(f"{summary['changes']} Änderungen, {summary['without_requirement']} ohne Anforderung"
          f"{report.bots(summary)}; {approvals}. Bericht: {args.out / 'gaps.html'}")
    chosen = {report.KINDS[kind][0] for kind in args.fail_on}
    blocking = [gap for gap in result.evidence["gaps"] if args.fail_on_gaps or gap["code"] in chosen]
    if blocking:
        print(f"Gate: {len(blocking)} Lücken blockieren", file=sys.stderr)
    return 1 if blocking else 0


def _audit(args) -> int:
    git, path = Git(args.repo), args.path.replace("\\", "/")
    result = evidence.build(
        git, args.start, args.to, release_id="Audit", environment="simulated", built_by="lokal", since=args.since,
        forge=_forge(args), trust_trailers=args.trust_trailers, jira=args.jira, approvals=args.approvals,
        traces=args.traces, path=path, limit=args.limit)
    if not result.annex["changes"] and not git.has_path(git.resolve(args.to), path):
        raise ValueError(f"{path} gibt es in diesem Stand nicht, und keine Änderung im Zeitraum betrifft es")
    if args.json:
        sys.stdout.write(_dump({
            "path": path, "to": result.evidence["release"]["commit_range"]["to"],
            "approvals_checked": result.annex["approvals_checked"], "requirements": result.annex["requirements"],
            "changes": list(reversed(result.annex["changes"]))}).decode("utf-8"))
    else:
        print("\n".join(report.audit(result, path)))
    return 0


def _release(args) -> int:
    store = Store(args.db)
    components = sbom.read(args.sbom) if args.sbom else None
    result = _build(args, release_id=args.id, environment=args.env,
                    previous_hash=store.last_hash(), revision=store.next_revision(args.id))
    files = {
        "evidence.json": _dump(result.evidence),
        "annex.json": _dump(result.annex),
        "report.pdf": report.pdf(report.lines(result, bool(args.forge))),
        "report.html": page.html(result, bool(args.forge)).encode("utf-8"),
    }
    if args.sbom:
        files["sbom.json"] = args.sbom.read_bytes()
    integrity.write(args.out, files, args.sign)
    store.save(result.evidence, components)
    print(f"{args.id}: {result.evidence['status']}, {len(result.evidence['gaps'])} Lücken -> {args.out}")
    return 0


def _verify(args) -> int:
    if args.allowed_signers and not args.identity:
        raise ValueError("--allowed-signers braucht --identity")
    problems = integrity.verify(args.directory, args.allowed_signers, args.identity)
    for problem in problems:
        print(f"FEHLER: {problem}")
    if problems:
        return 1
    print("Unverändert. Signatur gültig." if args.allowed_signers
          else "Unverändert. Herkunft nicht belegt (ohne --allowed-signers geprüft).")
    return 0


def _affected(args) -> int:
    advisory = _json(args.osv)
    releases = Store(args.db).latest_releases()
    if not releases:
        raise ValueError(f"{args.db} enthält keine Releases")
    found = 0
    for release_id, components in releases:
        if components is None:
            print(f"{release_id}: unklar (keine SBOM)")
            continue
        finding = vuln.check(components, advisory)
        found += finding.status == "betroffen"
        print(f"{release_id}: {finding.status}" + (f" ({', '.join(finding.details)})" if finding.details else ""))
    return 1 if found else 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # Windows consoles default to cp1252; a commit subject may not fit.
            stream.reconfigure(errors="replace")
    args = _parser().parse_args(argv)
    handler = {"gaps": _gaps, "audit": _audit, "release": _release, "usage": _export, "verify": _verify,
               "affected": _affected}[args.command]
    try:
        return handler(args)
    except (GitError, forge.ForgeError, ValueError, KeyError, OSError) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
