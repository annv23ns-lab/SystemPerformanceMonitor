from core.network_monitor import NetworkMonitor


def test_network_interfaces():
    monitor = NetworkMonitor()

    interfaces = monitor.get_interfaces()

    assert isinstance(interfaces, list)
    assert len(interfaces) > 0


def test_interface_structure():
    monitor = NetworkMonitor()

    for interface in monitor.get_interfaces():

        assert "name" in interface
        assert "ipv4" in interface
        assert "ipv6" in interface
        assert "mac" in interface
        assert "is_up" in interface


def test_interface_status():
    monitor = NetworkMonitor()

    for interface in monitor.get_interfaces():

        assert isinstance(
            interface["is_up"], bool
        )


def test_network_speed():
    monitor = NetworkMonitor()

    io = monitor.get_network_speed()

    if io["upload_speed"] is not None:
        assert io["upload_speed"] >= 0

    if io["download_speed"] is not None:
        assert io["download_speed"] >= 0


def test_network_info_structure():
    monitor = NetworkMonitor()

    info = monitor.get_network_info()

    assert "interfaces" in info
    assert "io" in info
