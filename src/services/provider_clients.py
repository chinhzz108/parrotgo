"""Reuse SDK transports and retire changed configurations after requests finish."""

import atexit
from contextlib import contextmanager
from threading import Lock

_lock = Lock()
_clients = {}


@contextmanager
def provider_client(provider, configuration, factory):
    with _lock:
        entry = _clients.get(provider)
        if entry is None or entry["configuration"] != configuration:
            # Build first: a failed constructor must not leave the current
            # provider pointing at a retired, closed transport.
            new_client = factory()
            if entry:
                entry["retired"] = True
                if not entry["users"]:
                    entry["client"].close()
            entry = {"configuration": configuration, "client": new_client, "users": 0, "retired": False}
            _clients[provider] = entry
        entry["users"] += 1
    try:
        yield entry["client"]
    finally:
        with _lock:
            entry["users"] -= 1
            if entry["retired"] and not entry["users"]:
                entry["client"].close()


def close_clients():
    with _lock:
        entries = list(_clients.values())
        _clients.clear()
        for entry in entries:
            entry["retired"] = True
            if not entry["users"]:
                entry["client"].close()


atexit.register(close_clients)
