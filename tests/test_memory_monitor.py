from core.memory_monitor import MemoryMonitor


def test_ram_total():
    monitor = MemoryMonitor()

    ram = monitor.get_ram_info()

    assert ram["total"] > 0


def test_ram_usage_range():
    monitor = MemoryMonitor()

    ram = monitor.get_ram_info()

    assert 0 <= ram["usage_percent"] <= 100


def test_ram_available():
    monitor = MemoryMonitor()

    ram = monitor.get_ram_info()

    assert 0 <= ram["available"] <= ram["total"]
    assert 0 <= ram["used"] <= ram["total"]
    assert 0 <= ram["free"] <= ram["total"]


def test_swap_info():
    monitor = MemoryMonitor()

    swap = monitor.get_swap_info()

    assert swap["total"] >= 0
    assert 0 <= swap["used"] <= swap["total"]
    assert 0 <= swap["free"] <= swap["total"]
    assert 0 <= swap["usage_percent"] <= 100


def test_memory_info_structure():
    monitor = MemoryMonitor()

    info = monitor.get_memory_info()

    assert "ram" in info
    assert "swap" in info
