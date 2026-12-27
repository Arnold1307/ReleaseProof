"""Bundle, signature, database, SBOM queries and the command line."""

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from helpers import Repo

from releaseproof import cli, integrity, sbom, vuln

CYCLONEDX = {"bomFormat": "CycloneDX", "specVersion": "1.6", "components": [
    {"name": "log4j-core", "version": "2.14.1", "purl": "pkg:maven/org.apache.logging.log4j/log4j-core@2.14.1?type=jar",
     "components": [{"name": "leftpad", "version": "1.3.0", "purl": "pkg:npm/%40scope/leftpad@1.3.0"}]},
    {"name": "odd", "version": "2.0.RELEASE", "purl": "pkg:maven/com.example/odd@2.0.RELEASE"},
]}


def osv(ecosystem, name, *events, versions=None, kind="ECOSYSTEM"):
    entry = {"package": {"ecosystem": ecosystem, "name": name}}
    if events:
        entry["ranges"] = [{"type": kind, "events": list(events)}]
    if versions:
        entry["versions"] = versions
    return {"id": "X-1", "affected": [entry]}


def test_sbom_formats(tmp_path):
    cyclone, spdx, other = tmp_path / "c.json", tmp_path / "s.json", tmp_path / "o.json"
    cyclone.write_text(json.dumps(CYCLONEDX), encoding="utf-8")
    spdx.write_text(json.dumps({"spdxVersion": "SPDX-2.3", "packages": [
        {"name": "requests", "versionInfo": "2.31.0",
         "externalRefs": [{"referenceType": "purl", "referenceLocator": "pkg:pypi/requests@2.31.0"}]}]}),
        encoding="utf-8")
    other.write_text("{}", encoding="utf-8")

    assert [c.name for c in sbom.read(cyclone)] == ["log4j-core", "leftpad", "odd"]
    assert sbom.read(spdx)[0].purl == "pkg:pypi/requests@2.31.0"
    with pytest.raises(ValueError):
        sbom.read(other)


@pytest.mark.parametrize("advisory, expected", [
    (osv("Maven", "org.apache.logging.log4j:log4j-core", {"introduced": "2.0"}, {"fixed": "2.17.1"}), "betroffen"),
    (osv("Maven", "org.apache.logging.log4j:log4j-core", {"introduced": "2.15.0"}, {"fixed": "2.17.1"}), "nicht gefunden"),
    (osv("Maven", "org.apache.logging.log4j:log4j-core", {"introduced": "0"}, {"last_affected": "2.14.1"}), "betroffen"),
    (osv("npm", "@scope/leftpad", versions=["1.3.0"]), "betroffen"),
    (osv("Maven", "com.example:odd", {"introduced": "0"}, {"fixed": "3.0"}), "unklar"),
    (osv("Maven", "com.example:absent", {"introduced": "0"}), "nicht gefunden"),
    (osv("Debian:12", "log4j-core", {"introduced": "0"}), "unklar"),
])
def test_advisory_match(tmp_path, advisory, expected):
    path = tmp_path / "c.json"
    path.write_text(json.dumps(CYCLONEDX), encoding="utf-8")

    assert vuln.check(sbom.read(path), advisory).status == expected


def test_prerelease_sorts_before_its_release():
    assert vuln.compare("1.0.0-rc.1", "1.0.0") < 0
    assert vuln.compare("1.0.0-rc.2", "1.0.0-rc.10") < 0
    assert vuln.compare("1.0", "1.0.0") == 0
    assert vuln.compare("2.0.RELEASE", "2.0") is None


def project(tmp_path):
    (tmp_path / "repo").mkdir()
    repo = Repo(tmp_path / "repo")
    repo.commit("base")
    repo.git("tag", "v0")
    repo.commit("Änderung für Müller")
    bom = tmp_path / "bom.json"
    bom.write_text(json.dumps(CYCLONEDX), encoding="utf-8")
    return repo, bom


def release(tmp_path, repo, out, *extra, release_id="v1"):
    return cli.main(["release", "--repo", str(repo.path), "--id", release_id, "--from", "v0", "--env", "staging",
                     "--db", str(tmp_path / "n.db"), "--out", str(tmp_path / out), *extra])


def test_release_bundle_verifies_and_detects_tampering(tmp_path, capsys):
    repo, bom = project(tmp_path)
    assert release(tmp_path, repo, "out", "--sbom", str(bom)) == 0
    bundle = tmp_path / "out"
    assert {p.name for p in bundle.iterdir()} == {"evidence.json", "annex.json", "report.pdf", "report.html", "sbom.json",
                                                  "SHA256SUMS", "attestation.intoto.json"}
    assert (bundle / "report.pdf").read_bytes().startswith(b"%PDF-1.4")

    assert cli.main(["verify", str(bundle)]) == 0
    assert "Herkunft nicht belegt" in capsys.readouterr().out

    document = json.loads((bundle / "evidence.json").read_text(encoding="utf-8"))
    document["gaps"] = []
    (bundle / "evidence.json").write_text(json.dumps(document), encoding="utf-8")
    assert cli.main(["verify", str(bundle)]) == 1


def test_statement_catches_a_file_replaced_with_resealed_checksums(tmp_path, capsys):
    repo, bom = project(tmp_path)
    assert release(tmp_path, repo, "out", "--sbom", str(bom)) == 0
    bundle = tmp_path / "out"
    capsys.readouterr()

    # An attacker who also rewrites SHA256SUMS passes the checksum test; the in-toto subject must still fail.
    (bundle / "sbom.json").write_bytes(b'{"bomFormat": "CycloneDX", "components": []}')
    new_digest = hashlib.sha256((bundle / "sbom.json").read_bytes()).hexdigest()
    lines = [f"{new_digest}  sbom.json" if line.endswith("  sbom.json") else line
             for line in (bundle / "SHA256SUMS").read_text(encoding="utf-8").splitlines()]
    (bundle / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")

    assert cli.main(["verify", str(bundle)]) == 1
    assert "passt nicht zum Herkunftsnachweis" in capsys.readouterr().out


def test_releases_are_chained_and_rebuilds_get_a_new_revision(tmp_path):
    repo, bom = project(tmp_path)
    release(tmp_path, repo, "a")
    release(tmp_path, repo, "b")
    first = json.loads((tmp_path / "a" / "evidence.json").read_text(encoding="utf-8"))
    second = json.loads((tmp_path / "b" / "evidence.json").read_text(encoding="utf-8"))

    assert (first["release"]["revision"], second["release"]["revision"]) == (1, 2)
    assert second["integrity"]["previous_hash"] == first["integrity"]["hash"]


def test_affected_names_releases_and_says_where_it_cannot_tell(tmp_path, capsys):
    repo, bom = project(tmp_path)
    release(tmp_path, repo, "a", "--sbom", str(bom), release_id="with-bom")
    release(tmp_path, repo, "b", release_id="without-bom")
    advisory = tmp_path / "adv.json"
    advisory.write_text(json.dumps(osv("Maven", "org.apache.logging.log4j:log4j-core",
                                       {"introduced": "0"}, {"fixed": "2.17.1"})), encoding="utf-8")
    capsys.readouterr()

    assert cli.main(["affected", "--db", str(tmp_path / "n.db"), "--osv", str(advisory)]) == 1
    out = capsys.readouterr().out

    assert "with-bom: betroffen" in out
    assert "without-bom: unklar (keine SBOM)" in out


@pytest.mark.skipif(not shutil.which("ssh-keygen"), reason="ssh-keygen missing")
def test_signature_proves_origin(tmp_path, capsys):
    repo, _ = project(tmp_path)
    for name in ("key", "stranger"):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(tmp_path / name)], check=True)
    for name, key in (("signers", "key"), ("wrong", "stranger")):
        public = (tmp_path / f"{key}.pub").read_text(encoding="utf-8")
        (tmp_path / name).write_text(f"ci@example.com {public}", encoding="utf-8")
    assert release(tmp_path, repo, "out", "--sign", str(tmp_path / "key")) == 0
    bundle = str(tmp_path / "out")

    ok = cli.main(["verify", bundle, "--allowed-signers", str(tmp_path / "signers"), "--identity", "ci@example.com"])
    bad = cli.main(["verify", bundle, "--allowed-signers", str(tmp_path / "wrong"), "--identity", "ci@example.com"])

    assert (ok, bad) == (0, 1)


def test_gap_report_and_fail_switch(tmp_path, capsys):
    repo, _ = project(tmp_path)
    base = ["gaps", "--repo", str(repo.path), "--out", str(tmp_path / "g")]

    assert cli.main(base) == 0
    assert cli.main([*base, "--fail-on-gaps"]) == 1
    report = (tmp_path / "g" / "gaps.md").read_text(encoding="utf-8")
    assert "Änderung für Müller" in report
    assert "Ohne Freigabe durch eine zweite Person: nicht abgefragt" in report
    assert "nicht abgefragt" in report  # no forge was asked, so say so


def test_usage_errors_exit_2(tmp_path, capsys):
    assert cli.main(["gaps", "--repo", str(tmp_path), "--out", str(tmp_path / "o")]) == 2
    assert "Fehler:" in capsys.readouterr().err


def test_default_database_preserves_legacy_chain(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    legacy = tmp_path / ".nachweis" / "nachweis.db"
    legacy.parent.mkdir()
    legacy.touch()
    advisory = tmp_path / "advisory.json"
    advisory.write_text("{}", encoding="utf-8")

    assert cli._parser().parse_args(["affected", "--osv", str(advisory)]).db == legacy.relative_to(tmp_path)

    current = tmp_path / ".releaseproof" / "releaseproof.db"
    current.parent.mkdir()
    current.touch()
    assert cli._parser().parse_args(["affected", "--osv", str(advisory)]).db == current.relative_to(tmp_path)
