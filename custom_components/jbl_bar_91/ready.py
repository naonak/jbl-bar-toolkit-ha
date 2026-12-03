"""Readiness: whether the bar is on and settled (the remote's state "ready").

The remote lists what still runs or is due after a wake (pending: mode,
wake, control, eq, center…) and reports ready once nothing has been pending
for 3 s; after_play lists what still happens once audio plays (the kept
Front EQ, about 2 s muted about 6 s after Standard audio starts).
"""
from __future__ import annotations

from typing import Any


def ready_state(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    """The remote's readiness ({ready, pending, after_play, since_ms}), if it reports one."""
    value = (doc or {}).get("ready")
    return value if isinstance(value, dict) else None


def ready_reported(doc: dict[str, Any] | None) -> bool:
    return ready_state(doc) is not None


def is_ready(doc: dict[str, Any] | None) -> bool:
    return (ready_state(doc) or {}).get("ready") is True


def ready_list(doc: dict[str, Any] | None, key: str) -> list[str]:
    value = (ready_state(doc) or {}).get(key)
    return [str(x) for x in value] if isinstance(value, list) else []
