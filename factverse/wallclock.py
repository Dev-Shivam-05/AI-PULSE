"""A hard time limit for one blocking call. requests' `timeout` bounds the gap between two reads,
so a server that sends a byte every two seconds holds a caller for as long as it likes."""
from __future__ import annotations

import threading


class OutOfTime(Exception):
    """The call was still running at its limit (or there was no time left to start it)."""


def within(seconds: float, fn, *args, **kwargs):
    """fn's result or its exception; OutOfTime after `seconds`. The abandoned call ends with its own
    socket timeout, in a daemon thread that cannot hold the process open."""
    if seconds <= 0:
        raise OutOfTime()
    box: dict = {}

    def work():
        try:
            box["value"] = fn(*args, **kwargs)
        except BaseException as e:  # noqa: BLE001 - handed to the caller below
            box["error"] = e
    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(seconds)
    if "error" in box:
        raise box["error"]
    if "value" not in box:
        raise OutOfTime()
    return box["value"]
