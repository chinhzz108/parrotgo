"""Application output readiness, never proof that a person heard audio."""
from uuid import uuid4


class OutputDelivery:
    def __init__(self, required=False):
        self.required = required
        self.available = not required
        self.current = None
        self.finished = False
        self.acknowledged = False
        self.invalidated = False

    def start(self, response_id, segment_id):
        self.current = {'response_id': response_id, 'segment_id': segment_id,
                        'playback_id': uuid4().hex}
        self.finished = self.acknowledged = self.invalidated = False
        return dict(self.current)

    def output_state(self, available):
        self.available = available
        if not available:
            self.invalidated = True
            self.acknowledged = False

    def finish(self):
        self.finished = True

    def acknowledge(self, event):
        if (self.current and all(event.get(k) == v for k, v in self.current.items())
                and self.available and not self.invalidated and event.get('available') is True):
            self.acknowledged = True
            return True
        return False

    @property
    def eligible(self):
        return self.finished and (not self.required or (
            self.available and self.acknowledged and not self.invalidated))
