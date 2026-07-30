"""A process-wide toggle for verbose debug logging."""
from __future__ import annotations

import sys
import threading
from typing import TextIO

_enabled = False
_lock = threading.Lock()

# Writer is where debug output is written. Overridable in tests.
writer: TextIO = sys.stdout


def enable(v: bool) -> None:
    """Turns debug logging on or off."""
    global _enabled
    with _lock:
        _enabled = v


def enabled() -> bool:
    """Reports whether debug logging is currently on."""
    with _lock:
        return _enabled


def printf(fmt: str, *args) -> None:
    """Writes a debug line to writer when debug logging is enabled."""
    if not enabled():
        return
    message = fmt % args if args else fmt
    print(f"[debug] {message}", file=writer)
