"""Configuration, read from the environment and an optional `.env` file.

Real values never live in the repo: `.env` is gitignored and `.env.example`
ships obvious placeholders. Tests build a `Settings` directly and never read `.env`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, fields
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo

PLACEHOLDER = "replace-me"


class MissingSetting(RuntimeError):
    """A required setting is empty. The message says how to fix it."""


@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///inlet.db"
    admin_token: str = ""
    webhook_token: str = ""
    digest_webhook_url: str = ""
    webhook_dry_run: bool = True
    inlet_timezone: str = "Europe/Madrid"

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.inlet_timezone)

    def require(self, *names: str) -> None:
        missing = [n.upper() for n in names if not getattr(self, n)]
        if missing:
            raise MissingSetting(
                f"missing {', '.join(missing)}. "
                "Copy .env.example to .env (dev placeholders) and rerun."
            )


def _read_env_file(path: Path) -> dict[str, str]:
    """Parse KEY=value lines. A missing or unreadable file counts as empty."""
    try:
        text = path.read_text()
    except OSError:
        return {}
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip("'\"")
    return values


def load_settings(env_file: str | None = ".env") -> Settings:
    """Environment variables win over `.env`; unset keys keep their defaults."""
    file_values = _read_env_file(Path(env_file)) if env_file else {}
    kwargs: dict[str, str | bool] = {}
    for f in fields(Settings):
        key = f.name.upper()
        raw = os.environ.get(key, file_values.get(key))
        if raw is None:
            continue
        kwargs[f.name] = raw.lower() not in {"0", "false", "no", "off"} if f.type == "bool" else raw
    return Settings(**kwargs)  # type: ignore[arg-type]


@cache
def get_settings() -> Settings:
    return load_settings()
