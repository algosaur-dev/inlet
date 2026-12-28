# Spec: weekly digest

1. A digest covers one ISO week (e.g. `2026-W46`): Monday 00:00 to the next
   Monday 00:00 in local time (`INLET_TIMEZONE`), not UTC.
2. MUST count each signal once, however many tags it carries.
3. MUST exclude archived signals.
4. Groups signals by tag; a signal with no tags is listed under `untagged`.
5. Building the same week again replaces the stored digest.
6. `just digest` posts to the webhook only when `WEBHOOK_DRY_RUN=false` and the
   URL and token are real; otherwise it is a dry run and nothing leaves the machine.
