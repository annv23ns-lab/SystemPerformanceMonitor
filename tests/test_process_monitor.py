import pytest

from core.process_monitor import ProcessMonitor


@pytest.fixture
def monitor():

    # Khong chay __init__ de tranh quet tien trinh
    return ProcessMonitor.__new__(ProcessMonitor)


@pytest.fixture
def sample_processes():

    return [
        {
            "pid": 0,
            "name": "System Idle Process",
            "cpu_percent": 900,
            "memory_rss": 0
        },
        {
            "pid": 101,
            "name": "chrome.exe",
            "cpu_percent": 30,
            "memory_rss": 500000000
        },
        {
            "pid": 102,
            "name": "python.exe",
            "cpu_percent": 50,
            "memory_rss": 100000000
        },
        {
            "pid": 103,
            "name": "Code.exe",
            "cpu_percent": 20,
            "memory_rss": 800000000
        }
    ]


def test_top_cpu_sorting(monitor, sample_processes):

    result = monitor.get_top_cpu(sample_processes)

    assert result[0]["name"] == "python.exe"


def test_exclude_idle_process(monitor, sample_processes):

    result = monitor.get_top_cpu(sample_processes)

    assert all(
        process["pid"] != 0
        for process in result
    )


def test_top_memory_sorting(monitor, sample_processes):

    result = monitor.get_top_memory(sample_processes)

    assert result[0]["name"] == "Code.exe"


def test_process_limit(monitor, sample_processes):

    result = monitor.get_top_cpu(
        sample_processes,
        limit=2
    )

    assert len(result) == 2


def test_empty_process_list(monitor):

    assert monitor.get_top_cpu([]) == []
    assert monitor.get_top_memory([]) == []
