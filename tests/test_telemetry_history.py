from concurrent.futures import ThreadPoolExecutor

import pytest
from services.telemetry_history import TelemetryHistory
from services.telemetry_transport import ProtocolError, TelemetryServer


def sample(key='client-1', cpu=10):
    return dict(version=1, client_id=key, collected_at='2026-12-13T12:00:00+00:00',
                cpu_percent=cpu, ram_percent=50, disk_percent=70)


def test_empty_and_isolation():
    history = TelemetryHistory()
    assert history.series('absent') == ()
    history.append(sample())
    history.append(sample('client-2', 20))
    assert history.series('client-1') == ((10., 50., 70.),)
    assert history.series('client-2') == ((20., 50., 70.),)


def test_bound_and_order():
    history = TelemetryHistory()
    for i in range(80):
        history.append(sample(cpu=i))
    series = history.series('client-1')
    assert len(series) == 60
    assert series[0][0] == 20 and series[-1][0] == 79


def test_invalid_does_not_change_history():
    history = TelemetryHistory()
    history.append(sample())
    with pytest.raises(ProtocolError):
        history.append(sample(cpu=101))
    assert len(history.series('client-1')) == 1


def test_client_bound():
    history = TelemetryHistory()
    for i in range(TelemetryServer.MAX_CLIENTS):
        history.append(sample(str(i)))
    with pytest.raises(ValueError):
        history.append(sample('extra'))
    assert history.series('extra') == ()
    history.append(sample('0'))
    assert len(history.series('0')) == 2


def test_concurrent_append_and_read():
    history = TelemetryHistory()
    def write(i):
        key = str(i % 2)
        history.append(sample(key, i))
        assert len(history.series(key)) <= history.MAX_POINTS
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(write, range(100)))
    assert len(history.series('0')) == len(history.series('1')) == 50
