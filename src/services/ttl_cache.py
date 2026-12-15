"""Thread-safe, bounded cache with independent copies and monotonic expiry."""

from collections import OrderedDict
from copy import deepcopy
from threading import Lock
from time import monotonic


class TTLCache:
    def __init__(self, max_entries=256, max_bytes=None, clock=monotonic):
        self._items = OrderedDict()
        self._lock = Lock()
        self._clock = clock
        self.max_entries = max_entries
        self.max_bytes = max_bytes
        self._bytes = 0

    def get(self, key):
        with self._lock:
            item = self._items.get(key)
            if item is None:
                return None
            expiry, value, size = item
            if expiry <= self._clock():
                self._items.pop(key)
                self._bytes -= size
                return None
            self._items.move_to_end(key)
            return deepcopy(value)

    def put(self, key, value, ttl):
        if ttl <= 0:
            return
        value = deepcopy(value)
        size = len(value) if isinstance(value, bytes) else 0
        if self.max_bytes is not None and size > self.max_bytes:
            return
        with self._lock:
            previous = self._items.pop(key, None)
            if previous:
                self._bytes -= previous[2]
            self._items[key] = (self._clock() + ttl, value, size)
            self._bytes += size
            while len(self._items) > self.max_entries or (self.max_bytes is not None and self._bytes > self.max_bytes):
                _, (_, _, removed) = self._items.popitem(last=False)
                self._bytes -= removed

    def clear(self):
        with self._lock:
            self._items.clear()
            self._bytes = 0

    def pop(self, key):
        with self._lock:
            item = self._items.pop(key, None)
            if item is None:
                return None
            expiry, value, size = item
            self._bytes -= size
            return deepcopy(value) if expiry > self._clock() else None
