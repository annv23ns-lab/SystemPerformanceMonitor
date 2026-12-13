import socket
import threading

import pytest
from services.telemetry_transport import (
    HOST, MAX_FRAME, ProtocolError, TelemetryServer, recv_frame,
    send_frame, submit_sample, validate_sample,
)


def sample(client_id='client-1'):
    return dict(version=1, client_id=client_id, collected_at='2026-12-12T10:00:00+07:00',
                cpu_percent=10, ram_percent=50, disk_percent=70)


@pytest.fixture
def receiver():
    with TelemetryServer(0) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server
        finally:
            server.stop()
            thread.join(5)
            assert not thread.is_alive()


def test_utc_and_numeric_normalization():
    result = validate_sample(sample())
    assert result['collected_at'] == '2026-12-12T03:00:00+00:00'
    assert type(result['cpu_percent']) is float


@pytest.mark.parametrize('change', [
    {'version': True}, {'version': 2}, {'client_id': ''}, {'client_id': 'a/b'},
    {'collected_at': '2026-12-12T10:00:00'}, {'cpu_percent': True},
    {'cpu_percent': '20'}, {'ram_percent': -1}, {'disk_percent': 101},
    {'cpu_percent': float('nan')}, {'disk_percent': float('inf')}, {'command': 'anything'},
])
def test_reject_invalid_sample(change):
    with pytest.raises(ProtocolError):
        validate_sample(dict(sample(), **change))


def test_round_trip_and_two_clients(receiver):
    assert submit_sample(sample(), receiver.port)['status'] == 'ok'
    assert submit_sample(sample('client-2'), receiver.port)['status'] == 'ok'
    assert submit_sample(dict(sample(), cpu_percent=20), receiver.port)['status'] == 'ok'
    state = receiver.snapshot()
    assert state['accepted'] == 3
    assert state['rejected'] == 0
    assert len(state['clients']) == 2
    assert state['clients']['client-1']['cpu_percent'] == 20
    state['clients']['client-1']['cpu_percent'] = -1
    assert receiver.snapshot()['clients']['client-1']['cpu_percent'] == 20


def test_invalid_frame_then_valid(receiver):
    with socket.create_connection((HOST, receiver.port), timeout=3) as conn:
        conn.sendall(b'{not json}\n')
        assert recv_frame(conn) == {'status': 'error'}
    submit_sample(sample(), receiver.port)
    assert receiver.snapshot()['rejected'] == 1
    assert receiver.snapshot()['accepted'] == 1


@pytest.mark.parametrize('payload', [b'x' * MAX_FRAME,
                                   b'{"a":1,"a":2}\n', b'\xff\n', b'{'])
def test_invalid_frame(payload):
    a, b = socket.socketpair()
    with a, b:
        a.sendall(payload)
        a.shutdown(socket.SHUT_WR)
        with pytest.raises(ProtocolError):
            recv_frame(b)


def test_fragmented_frame():
    a, b = socket.socketpair()
    with a, b:
        a.sendall(b'{"status":')
        a.sendall(b'"ok"}\n')
        assert recv_frame(b) == {'status': 'ok'}


def test_client_limit(receiver):
    for i in range(receiver.MAX_CLIENTS):
        submit_sample(sample(f'client-{i}'), receiver.port)
    with pytest.raises(ProtocolError):
        submit_sample(sample('overflow'), receiver.port)
    submit_sample(sample('client-0'), receiver.port)
    assert len(receiver.snapshot()['clients']) == receiver.MAX_CLIENTS
    assert receiver.snapshot()['rejected'] == 1


def test_frame_size():
    a, b = socket.socketpair()
    with a, b:
        with pytest.raises(ProtocolError):
            send_frame(a, {'data': 'a' * MAX_FRAME})
