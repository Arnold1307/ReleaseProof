#!/usr/bin/env bash
# Entry point for the GitHub Action. Inputs arrive as RELEASEPROOF_* environment variables,
# never by text substitution into this script.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$root/src"
command="${RELEASEPROOF_COMMAND:-gaps}"
out="${RELEASEPROOF_OUT:-releaseproof-out}"

args=("$command" --out "$out")
[ -n "${RELEASEPROOF_FROM:-}" ] && args+=(--from "$RELEASEPROOF_FROM")
[ -n "${RELEASEPROOF_SINCE:-}" ] && args+=(--since "$RELEASEPROOF_SINCE")
[ -n "${GITHUB_TOKEN:-}" ] && [ -n "${GITHUB_REPOSITORY:-}" ] && args+=(--forge github --slug "$GITHUB_REPOSITORY")
[ -n "${GITHUB_API_URL:-}" ] && [ -n "${GITHUB_TOKEN:-}" ] && args+=(--api-url "$GITHUB_API_URL")

[ -n "${RELEASEPROOF_APPROVALS:-}" ] && args+=(--approvals "$RELEASEPROOF_APPROVALS")
[ -n "${RELEASEPROOF_REVIEWS:-}" ] && args+=(--reviews "$RELEASEPROOF_REVIEWS")
[ -n "${RELEASEPROOF_COSTS:-}" ] && args+=(--costs "$RELEASEPROOF_COSTS")

case "$command" in
  gaps)
    [ "${RELEASEPROOF_FAIL_ON_GAPS:-false}" = "true" ] && args+=(--fail-on-gaps)
    [ -n "${RELEASEPROOF_FAIL_ON:-}" ] && args+=(--fail-on "$RELEASEPROOF_FAIL_ON") ;;
  release)
    args+=(--id "${RELEASEPROOF_RELEASE_ID:?release-id fehlt}" --env "${RELEASEPROOF_ENVIRONMENT:?environment fehlt}")
    [ -n "${RELEASEPROOF_SBOM:-}" ] && args+=(--sbom "$RELEASEPROOF_SBOM")
    [ -n "${RELEASEPROOF_DB:-}" ] && args+=(--db "$RELEASEPROOF_DB") ;;
  *) echo "Fehler: command muss gaps oder release sein" >&2; exit 2 ;;
esac

# git-ai records live in notes, which a checkout does not fetch.
git fetch --quiet origin '+refs/notes/ai:refs/notes/ai' 2>/dev/null || true

status=0
"${RELEASEPROOF_PYTHON:-python3}" -m releaseproof "${args[@]}" || status=$?
if [ -f "$out/gaps.md" ] && [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  cat "$out/gaps.md" >> "$GITHUB_STEP_SUMMARY"
fi
exit "$status"
