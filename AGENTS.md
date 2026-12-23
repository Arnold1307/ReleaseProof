# Agent instructions

Read [the engineering guide](docs/engineering-guide.md), [README](README.md), [Introduction](INTRODUCTION.md), [DESIGN](docs/DESIGN.md), and the affected source/tests before changing ReleaseProof.

- Evidence must retain provenance and limitations; do not imply that a metric proves quality or security.
- Keep CLI, GitHub Action, output schema, tests, and docs consistent.
- Use synthetic/local repositories for demos; do not expose tokens, private source, or personal metrics.
- Distinguish locally exported measurements from CI/release accounting.
- Run relevant tests from README and `git diff --check`.

Use the [documentation skill](.agents/skills/documentation-maintenance/SKILL.md) and [read-only reviewer](.agents/agents/documentation-reviewer.md) for documentation changes.

## Agents and skills for this code

Read the matching file before you start; Claude Code loads them by itself.

| File | Use for |
|---|---|
| [`releaseproof-nachweis-regel`](.claude/skills/releaseproof-nachweis-regel/SKILL.md) | Skill: Nachweis- oder Lückenregel in ReleaseProof ändern |
| [`releaseproof-ki-kosten`](.claude/skills/releaseproof-ki-kosten/SKILL.md) | Skill: KI-Nutzung und Preise in ReleaseProof pflegen |
| [`releaseproof-integritaet-reviewer`](.claude/agents/releaseproof-integritaet-reviewer.md) | Agent: Prüft ReleaseProof-Änderungen auf falsche Nachweise, gebrochene Hash-Ketten und unsichere Ausgabe |
