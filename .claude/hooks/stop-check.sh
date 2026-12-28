#!/usr/bin/env bash
# .claude/hooks/stop-check.sh — the agent can't finish on red
input=$(cat)                       # the harness sends JSON on stdin
# Already sent back once by this hook? Let it stop, so an
# unfixable failure can't loop forever.
if [ "$(jq -r '.stop_hook_active // false' <<<"$input")" = "true" ]; then
  exit 0
fi
if ! just check >/tmp/inlet-check.log 2>&1; then
  { echo "just check failed - fix before finishing:"
    tail -n 20 /tmp/inlet-check.log; } >&2
  exit 2                           # 2 = block; stderr goes to the agent
fi
exit 0
