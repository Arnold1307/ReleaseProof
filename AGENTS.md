# Agent instructions

Read [the engineering guide](docs/engineering-guide.md), [README](README.md), [Introduction](INTRODUCTION.md), [DESIGN](docs/DESIGN.md), and the affected source/tests before changing ReleaseProof.

- Evidence must retain provenance and limitations; do not imply that a metric proves quality or security.
- Keep CLI, GitHub Action, output schema, tests, and docs consistent.
- Use synthetic/local repositories for demos; do not expose tokens, private source, or personal metrics.
- Distinguish locally exported measurements from CI/release accounting.
- Run relevant tests from README and `git diff --check`.

Use the [documentation skill](.agents/skills/documentation-maintenance/SKILL.md) and [read-only reviewer](.agents/agents/documentation-reviewer.md) for documentation changes.

