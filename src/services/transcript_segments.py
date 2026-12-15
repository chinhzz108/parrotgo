"""Stable recognition identities; never merge utterances by text similarity."""
from uuid import uuid4
from collections import OrderedDict


class TranscriptSegments:
    def __init__(self):
        self.active = {}
        self.bindings = OrderedDict()

    def identify(self, track, provider_id, is_final):
        key = (track, provider_id)
        item = self.bindings.get(key) if provider_id else None
        item = item or self.active.get(track) or provider_id or uuid4().hex
        if provider_id:
            self.bindings[key] = item
            self.bindings.move_to_end(key)
            while len(self.bindings) > 256:
                self.bindings.popitem(last=False)
        if is_final:
            if self.active.get(track) == item:
                self.active.pop(track, None)
        else:
            self.active[track] = item
        return item

    def discard(self, track):
        self.active.pop(track, None)
