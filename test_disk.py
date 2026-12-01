import time
from core.disk_monitor import DiskMonitor


def bytes_to_gib(value):
    return round(value / (1024 ** 3), 2)


def bytes_to_mib(value):
    return round(value / (1024 ** 2), 2)


def main():
    monitor = DiskMonitor()

    # Tạo khoảng thời gian lấy mẫu
    time.sleep(1)

    disk_info = monitor.get_disk_info()

    print("=" * 50)
    print("DISK MONITOR TEST")
    print("=" * 50)

    print("\n[1] DISK PARTITIONS")

    for partition in disk_info["partitions"]:
        print("-" * 50)

        print("Device:", partition["device"])
        print("Mount Point:", partition["mountpoint"])
        print("File System:", partition["filesystem"])
        print("Total:", bytes_to_gib(partition["total"]), "GiB")
        print("Used:", bytes_to_gib(partition["used"]), "GiB")
        print("Free:", bytes_to_gib(partition["free"]), "GiB")
        print("Usage:", partition["usage_percent"], "%")

    print("\n[2] DISK I/O INFORMATION")
    print("-" * 50)

    io = disk_info["io"]

    if io["read_speed"] is None:
        print("Disk I/O information is unavailable.")

    else:
        print("Read Speed:", bytes_to_mib(io["read_speed"]), "MiB/s")
        print("Write Speed:", bytes_to_mib(io["write_speed"]), "MiB/s")
        print("Read Count:", io["read_count"])
        print("Write Count:", io["write_count"])
        print("Total Read:", bytes_to_gib(io["total_read"]), "GiB")
        print("Total Write:", bytes_to_gib(io["total_write"]), "GiB")

    print("\n" + "=" * 50)
    print("Disk monitoring completed successfully!")
    print("=" * 50)


if __name__ == "__main__":
    main()
