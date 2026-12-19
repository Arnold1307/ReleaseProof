"""Command line. Exit codes: 0 fine, 1 finding (gaps, tampering, affected), 2 error."""

import argparse
import json
import os
import sys
from pathlib import Path

from releaseproof import evidence, forge, integrity, report, requirements, sbom, usage, vuln
from releaseproof.gitrepo import Git, GitError
from releaseproof.store import Store


def _default_database() -> Path:
    current = Path(".releaseproof/releaseproof.db")
    legacy = Path(".nachweis/nachweis.db")
    return legacy if legacy.is_file() and not current.exists() else current


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="releaseproof", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--repo", default=".", type=Path)
    shared.add_argument("--from", dest="start", help="Stand des vorigen Releases (ausschließlich)")
    shared.add_argument("--to", default="HEAD")
    shared.add_argument("--since", help="nur Änderungen ab diesem Datum")
    shared.add_argument("--out", required=True, type=Path)
    shared.add_argument("--forge", choices=["github", "gitlab"], help="Freigaben dort abfragen")
    shared.add_argument("--slug", help="owner/name bzw. Gruppe/Projekt")
    shared.add_argument("--api-url")
    shared.add_argument("--trust-trailers", action="store_true",
                        help="Approved-by/Reviewed-by aus Commits als Freigabe zählen (Selbstauskunft)")
    shared.add_argument("--jira", type=Path, help="CSV-Export aus Jira")
    shared.add_argument("--approvals", type=Path, help="JSON mit Freigaben der Anforderungen")
    shared.add_argument("--reviews", type=Path, help="JSON: Merge-Commit -> Review-Bericht")
    shared.add_argument("--costs", type=Path, help="JSON-Liste der KI-Nutzung mit Kosten")
    shared.add_argument("--traces", type=Path, help="Agent-Trace-Datei oder -Ordner")
    shared.add_argument("--usage", type=Path, action="append", default=[],
                        help="Export aus 'releaseproof usage', mehrfach für mehrere Entwickler")
    shared.add_argument("--claude-logs", type=Path, help="Claude-Code-Protokolle direkt lesen (~/.claude/projects)")
    shared.add_argument("--also", type=Path, action="append", default=[],
                        help="weiterer Arbeitsordner, z. B. ein entfernter Worktree")
    shared.add_argument("--prices", type=Path, help="Listenpreise je Modell (JSON)")
    shared.add_argument("--built-by", default=os.environ.get("GITHUB_ACTOR")
                        or os.environ.get("GITLAB_USER_LOGIN") or "lokal")

    gaps = commands.add_parser("gaps", parents=[shared], help="Lückenbericht für ein bestehendes Repo")
    gaps.add_argument("--fail-on-gaps", action="store_true")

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
    if not token or not args.slug:
        raise ValueError(f"--forge {args.forge} braucht --slug und die Umgebungsvariable {variable}")
    client = forge.GitHub if args.forge == "github" else forge.GitLab
    return client(args.slug, token, **({"api": args.api_url} if args.api_url else {}))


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
    result = _build(args, release_id="Lückenbericht", environment="simulated")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "gaps.md").write_text(report.markdown(result, bool(args.forge)), encoding="utf-8")
    (args.out / "evidence.json").write_bytes(_dump(result.evidence))
    (args.out / "annex.json").write_bytes(_dump(result.annex))
    summary = result.annex["summary"]
    print(f"{summary['changes']} Änderungen, {summary['without_requirement']} ohne Anforderung, "
          f"{summary['without_approval']} ohne Freigabe. Bericht: {args.out / 'gaps.md'}")
    return 1 if args.fail_on_gaps and result.evidence["gaps"] else 0


def _release(args) -> int:
    store = Store(args.db)
    components = sbom.read(args.sbom) if args.sbom else None
    result = _build(args, release_id=args.id, environment=args.env,
                    previous_hash=store.last_hash(), revision=store.next_revision(args.id))
    files = {
        "evidence.json": _dump(result.evidence),
        "annex.json": _dump(result.annex),
        "report.pdf": report.pdf(report.lines(result, bool(args.forge))),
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
    args = _parser().parse_args(argv)
    handler = {"gaps": _gaps, "release": _release, "usage": _export, "verify": _verify,
               "affected": _affected}[args.command]
    try:
        return handler(args)
    except (GitError, forge.ForgeError, ValueError, KeyError, OSError) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
