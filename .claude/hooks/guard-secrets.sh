#!/usr/bin/env bash
# .claude/hooks/guard-secrets.sh — PreToolUse on shell commands
input=$(cat)
cmd=$(jq -er '.tool_input.command // ""' <<<"$input") \
  || { echo "guard: can't parse hook input" >&2; exit 2; }  # fail closed
if grep -Eq '\.env|secrets/' <<<"$cmd"; then
  echo "guard: commands touching .env or secrets/ are blocked" >&2
  exit 2
fi
exit 0
