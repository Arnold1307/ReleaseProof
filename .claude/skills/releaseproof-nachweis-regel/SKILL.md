---
name: releaseproof-nachweis-regel
description: "Nachweis- oder Lückenregel in ReleaseProof ändern – neue Quelle für Anforderungen oder Freigaben, Lückencode, Testbeleg, GitHub- oder GitLab-Review."
---

# Nachweis-Regel

**Unbekannt ist nicht dasselbe wie fehlend.** Eine nicht gefragte oder gescheiterte Quelle ergibt „unbekannt“ oder einen Fehler, nie „nicht freigegeben“ und nie „in Ordnung“.

1. Test mit einem kleinen Git-Repo in `tests/` schreiben (Muster in `tests/test_evidence.py`): einmal belegt, einmal Lücke, einmal unbekannt.
2. Am richtigen Ort ändern: Regeln in `src/releaseproof/evidence.py`, GitHub und GitLab in `src/releaseproof/forge.py`, Git-Aufrufe nur in `src/releaseproof/gitrepo.py`.
3. Als Freigabe zählt ein anderer Mensch als der Autor, kein Bot, auf dem letzten Stand.
4. Als Testbeleg zählen nur Testdateien mit vollem Verweis wie `SPEC-21#AK-1`.
5. Verweise aus dem Pull Request bleiben als solche erkennbar und werden nicht mit Commit-Text vermischt.
6. Eine neue Lückenart in den Schalter `--fail-on`, in Konsole, HTML und JSON aufnehmen.

Fertig, wenn alle drei Fälle getestet sind und `python demo/run_demo.py` weiter eine saubere und eine unsaubere Änderung zeigt.
