import time

from services.monitor_service import MonitorService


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

    monitor = MonitorService()

    # Tao khoang thoi gian lay mau ban dau
    time.sleep(1)

    snapshot = monitor.get_snapshot()

    system = snapshot["system"]
    cpu = snapshot["cpu"]
    ram = snapshot["memory"]["ram"]
    swap = snapshot["memory"]["swap"]
    disk = snapshot["disk"]
    network = snapshot["network"]
    process = snapshot["process"]

    print("=" * 60)
    print("SYSTEM PERFORMANCE MONITOR - INTEGRATION TEST")
    print("=" * 60)

    print("\nTimestamp:", snapshot["timestamp"])

    print("\n[1] SYSTEM")
    print("Hostname:", system["hostname"])
    print("OS:", system["os"], system["os_release"])
    print("Architecture:", system["architecture"])

    print("\n[2] CPU")
    print("Physical Cores:", cpu["physical_cores"])
    print("Logical Cores:", cpu["logical_cores"])
    print("CPU Usage:", cpu["usage_percent"], "%")

    print("\n[3] MEMORY")
    print("Total RAM:", bytes_to_gib(ram["total"]), "GiB")
    print("Used RAM:", bytes_to_gib(ram["used"]), "GiB")
    print("RAM Usage:", ram["usage_percent"], "%")
    print("Swap Usage:", swap["usage_percent"], "%")

    print("\n[4] DISK")

    for partition in disk["partitions"]:
        print(
            partition["device"],
            "- Usage:",
            partition["usage_percent"],
            "%"
        )

    print(
        "Read Speed:",
        format_speed(disk["io"]["read_speed"])
    )

    print(
        "Write Speed:",
        format_speed(disk["io"]["write_speed"])
    )

    print("\n[5] NETWORK")

    print(
        "Interfaces:",
        len(network["interfaces"])
    )

    print(
        "Upload:",
        format_speed(network["io"]["upload_speed"])
    )

    print(
        "Download:",
        format_speed(network["io"]["download_speed"])
    )

    print("\n[6] PROCESSES")

    print(
        "Total Processes:",
        process["total_processes"]
    )

    print(
        "Collected Processes:",
        process["collected_processes"]
    )

    print("\nTop 3 CPU Processes:")

    logical_cores = cpu["logical_cores"] or 1

    for item in process["top_cpu"][:3]:

        normalized_cpu = (
            item["cpu_percent"] / logical_cores
        )

        print(
            f"{item['name']}: "
            f"{normalized_cpu:.2f}%"
        )

    print("\n[7] APPLICATION PERFORMANCE")

    print(
        "Collection Time:",
        snapshot["collection_time_ms"],
        "ms"
    )

    print("\n" + "=" * 60)
    print("All monitoring modules integrated successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()
