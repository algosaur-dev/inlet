from dataclasses import replace

import pytest

from inlet.settings import Settings
from inlet.webhook import WebhookError, post_digest


def test_dry_run_is_the_default(settings: Settings) -> None:
    assert settings.webhook_dry_run is True
    assert post_digest("hello", settings).startswith("[dry-run] would POST")


def test_refuses_placeholders_even_when_dry_run_is_off(settings: Settings) -> None:
    live = replace(settings, webhook_dry_run=False)  # the fixture URL is *.invalid
    with pytest.raises(WebhookError, match="placeholder"):
        post_digest("hello", live)
    placeholder_token = replace(
        live, webhook_token="replace-me", digest_webhook_url="https://chat.acme.test/hook"
    )
    with pytest.raises(WebhookError, match="placeholder"):
        post_digest("hello", placeholder_token)
