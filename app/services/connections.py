"""Single-process registry. Dispose idle pools on access and on shutdown."""
from threading import Lock
from time import monotonic


class Registry:
    def __init__(self, ttl=900, capacity=32, clock=monotonic):
        self.ttl, self.capacity, self.clock = ttl, capacity, clock
        self.entries = {}
        self.lock = Lock()

    def _prune(self):
        for key, (engine, last) in list(self.entries.items()):
            if self.clock() - last >= self.ttl:
                del self.entries[key]
                engine.dispose()

    def add(self, key, engine):
        with self.lock:
            self._prune()
            if len(self.entries) >= self.capacity:
                raise ValueError("Connection limit reached")
            self.entries[key] = (engine, self.clock())

    def get(self, key):
        with self.lock:
            self._prune()
            if key in self.entries:
                engine = self.entries[key][0]
                self.entries[key] = (engine, self.clock())
                return engine

    def close(self):
        with self.lock:
            for engine, _ in self.entries.values():
                engine.dispose()
            self.entries.clear()
