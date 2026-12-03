"""Announcements: sounds the bar plays once (remote extension bar91.announce).

The bar's remote plays them through the bar's own Cast receiver: from standby
it wakes the bar without switching it to Standard or applying the Front EQ
again (both would cut the sound), raises the volume to a minimum first, and
puts volume, source and standby back after a chosen delay.
"""
from __future__ import annotations

import re
from typing import Any

ANNOUNCE = "bar91.announce"
# Status of the remote's announcer (extensions["bar91.announce"]["status"]).
ANNOUNCE_STARTING = ("queued", "starting")
ANNOUNCE_AFTER = ("waiting", "restoring")
CAST_DEFAULT_RECEIVER = "CC1AD845"  # the Cast app the remote launches for a sound

# Options of the config entry: defaults for every announcement.
CONF_VOLUME = "announce_volume"
CONF_RESTORE = "announce_restore"
CONF_RESTORE_AFTER = "announce_restore_after"
CONF_SKIP_ON_TV = "announce_skip_on_tv"
DEFAULT_VOLUME = 10  # 0: volume and mute left as they are
DEFAULT_RESTORE = True
DEFAULT_RESTORE_AFTER = 10  # seconds
DEFAULT_SKIP_ON_TV = False
VOLUME_MAX = 30
RESTORE_AFTER_MAX = 3600
URL_MAX = 1024
CONTENT_TYPE = re.compile(r"^[a-z]+/[A-Za-z0-9.+-]+$")


def announce_state(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    """The announcer's state (status, url, title, restore_at_ms, error), if the remote has it."""
    value = ((doc or {}).get("extensions") or {}).get(ANNOUNCE)
    return value if isinstance(value, dict) else None


def announce_installed(doc: dict[str, Any] | None) -> bool:
    """True when the remote plays announcements (its state carries the extension, even idle)."""
    return announce_state(doc) is not None


def announce_status(doc: dict[str, Any] | None) -> str | None:
    status = (announce_state(doc) or {}).get("status")
    return status if isinstance(status, str) else None


def announcing(doc: dict[str, Any] | None) -> bool:
    """An announcement is queued, plays, or waits to put the bar back."""
    return announce_status(doc) not in (None, "idle")


def announce_parameters(
    url: str,
    content_type: str | None,
    options: dict[str, Any],
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The action's parameters: the entry's options, then the call's own values.

    content_type is passed on only when it is a media type (Home Assistant's
    "music" is not: the remote then names the type from the address).
    """
    settings = {
        "volume": options.get(CONF_VOLUME, DEFAULT_VOLUME),
        "restore": options.get(CONF_RESTORE, DEFAULT_RESTORE),
        "restore_after": options.get(CONF_RESTORE_AFTER, DEFAULT_RESTORE_AFTER),
        "skip_on_tv": options.get(CONF_SKIP_ON_TV, DEFAULT_SKIP_ON_TV),
        "title": None,
    }
    for key, value in (overrides or {}).items():
        if key in settings and value is not None:
            settings[key] = value
    parameters: dict[str, Any] = {"url": url}
    if content_type and CONTENT_TYPE.match(content_type) and len(content_type) <= 64:
        parameters["content_type"] = content_type
    if settings["title"]:
        parameters["title"] = str(settings["title"])[:64]
    volume = int(settings["volume"] or 0)
    if volume > 0:
        parameters["volume"] = min(volume, VOLUME_MAX)
    parameters["restore"] = bool(settings["restore"])
    parameters["restore_after_s"] = max(0, min(int(settings["restore_after"]), RESTORE_AFTER_MAX))
    if settings["skip_on_tv"]:
        parameters["skip_on_tv"] = True
    return parameters
