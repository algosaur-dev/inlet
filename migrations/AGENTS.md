# Migration rules
- Every migration is reversible: write downgrade() too.
- Never edit a migration that has merged; add a new one.
- Run `just check` plus `alembic upgrade head` on a scratch db.
