"""Post the digest to the team-chat webhook: Inlet's one outbound call.

Safe by default: unless `WEBHOOK_DRY_RUN=false` *and* a real URL and token are
configured, nothing leaves the machine; the payload is described instead.
"""

from __future__ import annotations

import json
import urllib.request
from urllib.parse import urlsplit

from inlet.settings import PLACEHOLDER, Settings

PLACEHOLDER_HOST_SUFFIXES = (".invalid", ".example", "example.com", "example.org", "localhost")


class WebhookError(RuntimeError):
    pass


def _looks_like_placeholder(settings: Settings) -> bool:
    host = (urlsplit(settings.digest_webhook_url).hostname or "").lower()
    return (
        not host
        or PLACEHOLDER in settings.webhook_token
        or PLACEHOLDER in settings.digest_webhook_url
        or host.endswith(PLACEHOLDER_HOST_SUFFIXES)
    )


def post_digest(summary: str, settings: Settings) -> str:
    """Send the digest, or explain why it wasn't sent. Returns a one-line status."""
    payload = json.dumps({"text": summary}).encode()
    if settings.webhook_dry_run:
        target = settings.digest_webhook_url or "(unset)"
        return f"[dry-run] would POST {len(payload)} bytes to {target}; nothing was sent"
    if _looks_like_placeholder(settings):
        raise WebhookError(
            "refusing to post: WEBHOOK_TOKEN or DIGEST_WEBHOOK_URL is still a placeholder"
        )
    request = urllib.request.Request(
        settings.digest_webhook_url,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.webhook_token}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            host = urlsplit(settings.digest_webhook_url).hostname
            return f"posted digest to {host} ({response.status})"
    except OSError as err:
        raise WebhookError(f"webhook post failed: {err}") from err
