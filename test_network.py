import time
from core.network_monitor import NetworkMonitor


def bytes_to_gib(value):
    return round(value / (1024 ** 3), 2)


def format_speed(value):
    if value is None:
        return "N/A"

    if value >= 1024 ** 2:
        return f"{value / (1024 ** 2):.2f} MiB/s"

    if value >= 1024:
        return f"{value / 1024:.2f} KiB/s"

    return f"{value:.2f} B/s"


def main():
    monitor = NetworkMonitor()

    time.sleep(1)

    network_info = monitor.get_network_info()

    print("=" * 50)
    print("NETWORK MONITOR TEST")
    print("=" * 50)

    print("\n[1] NETWORK INTERFACES")

    for interface in network_info["interfaces"]:

        print("-" * 50)

        print("Interface:", interface["name"])

        print(
            "Status:",
            "UP" if interface["is_up"] else "DOWN"
        )

        print("IPv4:", ", ".join(interface["ipv4"]) or "N/A")
        print("IPv6:", ", ".join(interface["ipv6"]) or "N/A")
        print("MAC Address:", interface["mac"] or "N/A")

        speed = interface["speed"]

        print(
            "Link Speed:",
            f"{speed} Mbps" if speed else "N/A"
        )

        print("MTU:", interface["mtu"])

    print("\n[2] NETWORK I/O INFORMATION")
    print("-" * 50)

    io = network_info["io"]

    print("Upload Speed:", format_speed(io["upload_speed"]))
    print("Download Speed:", format_speed(io["download_speed"]))

    if io["total_sent"] is not None:
        print("Total Sent:", bytes_to_gib(io["total_sent"]), "GiB")
        print("Total Received:", bytes_to_gib(io["total_received"]), "GiB")
        print("Packets Sent:", io["packets_sent"])
        print("Packets Received:", io["packets_received"])
    else:
        print("Network counters are unavailable.")

    print("\n" + "=" * 50)
    print("Network monitoring completed successfully!")
    print("=" * 50)


if __name__ == "__main__":
    main()
