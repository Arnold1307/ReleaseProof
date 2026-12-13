#!/usr/bin/env bash
# Entry point for the GitHub Action. Inputs arrive as NACHWEIS_* environment variables,
# never by text substitution into this script.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$root/src"
command="${NACHWEIS_COMMAND:-gaps}"
out="${NACHWEIS_OUT:-nachweis-out}"

args=("$command" --out "$out")
[ -n "${NACHWEIS_FROM:-}" ] && args+=(--from "$NACHWEIS_FROM")
[ -n "${NACHWEIS_SINCE:-}" ] && args+=(--since "$NACHWEIS_SINCE")
[ -n "${GITHUB_TOKEN:-}" ] && [ -n "${GITHUB_REPOSITORY:-}" ] && args+=(--forge github --slug "$GITHUB_REPOSITORY")
[ -n "${GITHUB_API_URL:-}" ] && [ -n "${GITHUB_TOKEN:-}" ] && args+=(--api-url "$GITHUB_API_URL")

case "$command" in
  gaps)
    [ "${NACHWEIS_FAIL_ON_GAPS:-false}" = "true" ] && args+=(--fail-on-gaps) ;;
  release)
    args+=(--id "${NACHWEIS_RELEASE_ID:?release-id fehlt}" --env "${NACHWEIS_ENVIRONMENT:?environment fehlt}")
    [ -n "${NACHWEIS_SBOM:-}" ] && args+=(--sbom "$NACHWEIS_SBOM")
    [ -n "${NACHWEIS_DB:-}" ] && args+=(--db "$NACHWEIS_DB") ;;
  *) echo "Fehler: command muss gaps oder release sein" >&2; exit 2 ;;
esac

# git-ai records live in notes, which a checkout does not fetch.
git fetch --quiet origin '+refs/notes/ai:refs/notes/ai' 2>/dev/null || true

status=0
"${NACHWEIS_PYTHON:-python3}" -m nachweis "${args[@]}" || status=$?
if [ -f "$out/gaps.md" ] && [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  cat "$out/gaps.md" >> "$GITHUB_STEP_SUMMARY"
fi
exit "$status"
