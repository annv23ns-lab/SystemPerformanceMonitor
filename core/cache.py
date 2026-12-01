import time


class DataCache:

    def __init__(self, ttl):
        self.ttl = ttl
        self.data = None
        self.last_updated = None

    def is_expired(self):

        if self.last_updated is None:
            return True

        elapsed = (
            time.monotonic() - self.last_updated
        )

        return elapsed >= self.ttl

    def get(self):
        return self.data

    def set(self, data):
        self.data = data
        self.last_updated = time.monotonic()

    def get_or_update(self, fetch_function):

        if self.is_expired():
            self.set(fetch_function())

        return self.data

    def clear(self):
        self.data = None
        self.last_updated = None
