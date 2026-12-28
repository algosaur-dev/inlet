from pathlib import Path

import pytest

from inlet.settings import MissingSetting, Settings, load_settings


def test_env_file_and_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = tmp_path / ".env"
    env.write_text("# dev\nADMIN_TOKEN=from-file\nWEBHOOK_DRY_RUN=false\nWEBHOOK_TOKEN='x'\n")
    monkeypatch.setenv("WEBHOOK_TOKEN", "from-env")
    settings = load_settings(str(env))
    assert settings.admin_token == "from-file"
    assert settings.webhook_token == "from-env"
    assert settings.webhook_dry_run is False


def test_missing_env_file_means_defaults(tmp_path: Path) -> None:
    assert load_settings(str(tmp_path / "nope")).webhook_dry_run is True


def test_require_names_what_is_missing() -> None:
    with pytest.raises(MissingSetting, match="WEBHOOK_TOKEN"):
        Settings().require("webhook_token")
