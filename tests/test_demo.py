"""The demo is the sales proof, so it must not rot."""

import runpy
from pathlib import Path

import pytest

DEMO = Path(__file__).resolve().parent.parent / "demo" / "run_demo.py"


def test_demo_shows_clean_and_unclean_change_tampering_and_the_affected_release(tmp_path, capsys):
    run = runpy.run_path(str(DEMO))["run"]

    run(tmp_path / "demo")
    out = capsys.readouterr().out

    assert "with_gaps" in out
    assert "Unverändert" in out
    assert "evidence.json wurde verändert" in out
    assert "v1.1.0: betroffen (log4j-core 2.14.1)" in out
    run(tmp_path / "demo")  # can be repeated


def test_demo_never_deletes_a_folder_it_did_not_create(tmp_path):
    (tmp_path / "important.txt").write_text("keep", encoding="utf-8")

    with pytest.raises(SystemExit):
        runpy.run_path(str(DEMO))["run"](tmp_path)

    assert (tmp_path / "important.txt").exists()
