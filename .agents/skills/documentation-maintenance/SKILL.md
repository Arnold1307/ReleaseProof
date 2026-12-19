---
name: releaseproof-documentation-maintenance
description: Use when documenting ReleaseProof evidence schemas, CLI, GitHub Action, provenance, local demo, or metric interpretation.
---

# ReleaseProof documentation maintenance

Read [the engineering guide](../../../docs/engineering-guide.md), README, and affected source/tests.

## Workflow

1. Trace each documented value from its producer through serialization to the CLI/action output.
2. Preserve provenance, timestamp/version context, and limitations; never present token/cost figures as quality scores.
3. Keep the GitHub Action, Python package, output schema, tests, and examples aligned.
4. Use only synthetic fixtures and the documented local demo. Never expose credentials or private repository contents.
5. Check README commands, Markdown links, and `git diff --check`; run relevant tests.

