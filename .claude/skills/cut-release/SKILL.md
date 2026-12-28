---
name: cut-release
description: Cut a tagged release of Inlet: version bump,
  changelog, tag, smoke-test checklist.
disable-model-invocation: true
allowed-tools: Bash(just check) Bash(git tag *)
---
1. Confirm `just check` is green on main.
2. Bump the version in pyproject.toml (and `version=` in inlet/api.py).
3. Update CHANGELOG.md from the merged PRs.
4. Commit: `chore(release): vX.Y.Z`.
5. Tag it: `git tag -a vX.Y.Z -m "vX.Y.Z"`. Don't push; the operator does.
6. Smoke test from a fresh clone of the tag:
   - `cp .env.example .env && just setup`
   - `just run`, then `curl -s localhost:8000/health` returns `{"status":"ok"}`
   - `just digest --week 2026-W46` prints the digest and a `[dry-run]` line
7. Report the tag and the smoke-test output. Stop there.
