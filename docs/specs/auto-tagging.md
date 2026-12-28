# Spec: auto-tagging
- MUST tag a signal on ingest using rules in rules.py.
- MUST support multiple tags per signal.
- A rule matches case-insensitively on the body.
- MUST expose POST /signals/retag to re-run rules on
  existing signals.
- MUST NOT change a signal's status or priority.
