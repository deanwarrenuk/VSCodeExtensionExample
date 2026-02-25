"""
dummymsg_async: a tiny in-memory messaging library.

Public API
----------
handle_response(handler)  – register a callback invoked with each response string.
send(message)             – enqueue a message; an "ACK: <message>" is delivered
                            asynchronously after a random 1–20 s simulated delay.

Design notes
------------
- Pure in-memory: no sockets, no subprocesses.
- Responses that arrive before a handler is registered are buffered (up to
  MAX_PENDING) and flushed in order when the handler is eventually registered.
- Background threads are daemon threads so they never block process exit.
"""
from __future__ import annotations

import random
import threading
from typing import Callable, Optional

Handler = Callable[[str], None]

MAX_PENDING = 100  # cap the buffer so a missing handler doesn't leak memory

_lock:    threading.Lock     = threading.Lock()
_handler: Optional[Handler]  = None
_pending: list[str]          = []


def handle_response(handler: Handler) -> None:
    """Register *handler* as the callback for incoming responses.
    Any responses that arrived before registration are flushed immediately,
    so callers never miss a message regardless of registration timing."""
    global _handler
    with _lock:
        _handler = handler
        pending, _pending[:] = list(_pending), []

    for response in pending:
        _safe_call(handler, response)


def send(message: str) -> None:
    """Schedule an async response for *message*.
    Fires a daemon timer thread that delivers "ACK: <message>" after a
    random 1–20 s delay, simulating real-world network latency."""
    if not isinstance(message, str):
        raise TypeError(f"message must be str, got {type(message).__name__!r}")

    t = threading.Timer(random.randint(1, 20), _deliver, args=(f"ACK: {message}",))
    t.daemon = True
    t.start()


def _deliver(response: str) -> None:
    """Called on a background timer thread when a simulated response is ready.
    Dispatches to the registered handler, or buffers if none is set yet."""
    with _lock:
        if _handler is None:
            if len(_pending) < MAX_PENDING:
                _pending.append(response)
            return
        handler = _handler

    _safe_call(handler, response)


def _safe_call(handler: Handler, response: str) -> None:
    """Invoke *handler* with *response*, swallowing exceptions so a buggy
    handler never crashes the background delivery thread."""
    try:
        handler(response)
    except Exception:
        pass