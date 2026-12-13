"""Chapter 6 TCP telemetry demonstration, restricted to the local computer.

One UTF-8 JSON line per connection, followed by a small acknowledgement.
No commands, credentials, filesystem access or database operations on the server.
"""
import json
import math
import re
import socket
import threading
import time
from datetime import datetime, timezone

HOST = '127.0.0.1'
PORT = 1400
MAX_FRAME = 4096
TIMEOUT = 3.0
METRICS = ('cpu_percent', 'ram_percent', 'disk_percent')
FIELDS = {'version', 'client_id', 'collected_at', *METRICS}


class ProtocolError(ValueError):
    pass


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProtocolError('duplicate JSON key')
        result[key] = value
    return result


def validate_sample(sample):
    if not isinstance(sample, dict) or set(sample) != FIELDS:
        raise ProtocolError('unexpected fields')
    if type(sample['version']) is not int or sample['version'] != 1:
        raise ProtocolError('unsupported version')
    client_id = sample['client_id']
    if not isinstance(client_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', client_id):
        raise ProtocolError('invalid client ID')
    stamp = sample['collected_at']
    try:
        if not isinstance(stamp, str) or len(stamp) > 40:
            raise ValueError
        dt = datetime.fromisoformat(stamp)
        if dt.utcoffset() is None:
            raise ValueError
        stamp = dt.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        raise ProtocolError('invalid timestamp') from None
    result = dict(sample, collected_at=stamp)
    for key in METRICS:
        value = sample[key]
        if type(value) not in (int, float) or not 0 <= value <= 100 or not math.isfinite(value):
            raise ProtocolError('invalid percentage')
        result[key] = float(value)
    return result


def send_frame(conn, obj):
    payload = json.dumps(obj, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('utf-8') + b'\n'
    if len(payload) > MAX_FRAME:
        raise ProtocolError('frame too large')
    conn.sendall(payload)


def recv_frame(conn):
    deadline = time.monotonic() + TIMEOUT
    buffer = bytearray()
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('frame deadline exceeded')
        conn.settimeout(remaining)
        part = conn.recv(min(1024, MAX_FRAME - len(buffer)))
        if not part:
            raise ProtocolError('incomplete frame')
        buffer.extend(part)
        if b'\n' in buffer:
            line, trailing = buffer.split(b'\n', 1)
            if trailing:
                raise ProtocolError('one frame per connection')
            try:
                return json.loads(line.decode('utf-8'), object_pairs_hook=_unique_object)
            except (UnicodeError, ValueError, RecursionError):
                raise ProtocolError('invalid JSON frame') from None
        if len(buffer) >= MAX_FRAME:
            raise ProtocolError('frame too large')


def _port(port, allow_zero=False):
    if type(port) is not int or not (0 if allow_zero else 1) <= port <= 65535:
        raise ValueError('invalid TCP port')
    return port


def submit_sample(sample, port=PORT):
    sample = validate_sample(sample)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as conn:
        conn.settimeout(TIMEOUT)
        conn.connect((HOST, _port(port)))
        send_frame(conn, sample)
        reply = recv_frame(conn)
        if reply != {'status': 'ok', 'client_id': sample['client_id']}:
            raise ProtocolError('sample was not acknowledged')
        return reply


class TelemetryServer:
    """Sequential short connections; latest sample per ID, bounded in memory."""
    MAX_CLIENTS = 16

    def __init__(self, port=PORT):
        self.port = _port(port, allow_zero=True)
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._latest = {}
        self._accepted = 0
        self._rejected = 0
        self._listener = None

    def __enter__(self):
        if self._listener is not None or self._stop.is_set():
            raise RuntimeError('server is single-use')
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.bind((HOST, self.port))
            listener.listen(8)
            listener.settimeout(0.2)
        except BaseException:
            listener.close()
            raise
        self._listener = listener
        self.port = listener.getsockname()[1]
        return self

    def __exit__(self, *args):
        self.stop()
        if self._listener is not None:
            self._listener.close()
            self._listener = None

    def stop(self):
        self._stop.set()

    def snapshot(self):
        with self._lock:
            return {'accepted': self._accepted, 'rejected': self._rejected,
                    'clients': {key: value.copy() for key, value in self._latest.items()}}

    def serve_forever(self, on_sample=None):
        listener = self._listener
        if listener is None:
            raise RuntimeError('open server with a context manager first')
        while not self._stop.is_set():
            try:
                conn, _ = listener.accept()
            except socket.timeout:
                continue
            with conn:
                try:
                    sample = validate_sample(recv_frame(conn))
                    with self._lock:
                        key = sample['client_id']
                        if key not in self._latest and len(self._latest) >= self.MAX_CLIENTS:
                            raise ProtocolError('client limit reached')
                        self._latest[key] = sample.copy()
                        self._accepted += 1
                except (ProtocolError, OSError):
                    with self._lock:
                        self._rejected += 1
                    try:
                        conn.settimeout(TIMEOUT)
                        send_frame(conn, {'status': 'error'})
                    except OSError:
                        pass
                    continue
                try:
                    conn.settimeout(TIMEOUT)
                    send_frame(conn, {'status': 'ok', 'client_id': key})
                except OSError:
                    # A sample can be accepted even if the ACK is lost.
                    pass
                if on_sample is not None:
                    on_sample(sample.copy())
