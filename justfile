# justfile — the agent's definition of done

# create the venv, install deps, seed the dev db
setup:
    uv sync
    uv run python -m inlet.seed

test:
    uv run pytest

lint:
    uv run ruff check .

typecheck:
    uv run mypy inlet

# the "is it done?" gate: runs the three recipes above
check: test lint typecheck

run:
    uv run uvicorn inlet.api:app --reload

# build this week's digest (or: just digest --week 2026-W46); a dry run unless configured
digest *args:
    uv run python -m inlet.digest {{args}}
