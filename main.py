import psutil
import platform
import os
from datetime import datetime
from config.settings import settings

def bytes_to_gb(value):
    return round(value / (1024 ** 3), 2)


def show_system_info():
    print("\n[1] SYSTEM INFORMATION")
    print("-" * 50)

    print("Hostname:", platform.node())
    print("Operating System:", platform.system())
    print("OS Version:", platform.release())
    print("Architecture:", platform.machine())

    boot_time = datetime.fromtimestamp(psutil.boot_time())
    print("Boot Time:", boot_time.strftime("%d/%m/%Y %H:%M:%S"))


def show_cpu_info():
    print("\n[2] CPU INFORMATION")
    print("-" * 50)

    print("Physical Cores:", psutil.cpu_count(logical=False))
    print("Logical Cores:", psutil.cpu_count(logical=True))
    print("CPU Usage:", psutil.cpu_percent(interval=1), "%")

    frequency = psutil.cpu_freq()

    if frequency:
        print("CPU Frequency:", round(frequency.current, 2), "MHz")


def show_memory_info():
    print("\n[3] MEMORY INFORMATION")
    print("-" * 50)

    memory = psutil.virtual_memory()

    print("Total RAM:", bytes_to_gb(memory.total), "GiB")
    print("Used RAM:", bytes_to_gb(memory.used), "GiB")
    print("Available RAM:", bytes_to_gb(memory.available), "GiB")
    print("RAM Usage:", memory.percent, "%")


def show_disk_info():
    print("\n[4] DISK INFORMATION")
    print("-" * 50)

    disk_path = os.path.abspath(os.sep)
    disk = psutil.disk_usage(disk_path)

    print("Disk Path:", disk_path)
    print("Total Disk:", bytes_to_gb(disk.total), "GiB")
    print("Used Disk:", bytes_to_gb(disk.used), "GiB")
    print("Free Disk:", bytes_to_gb(disk.free), "GiB")
    print("Disk Usage:", disk.percent, "%")


def show_network_info():
    print("\n[5] NETWORK INFORMATION")
    print("-" * 50)

    network = psutil.net_io_counters()

    print("Total Sent:", bytes_to_gb(network.bytes_sent), "GiB")
    print("Total Received:", bytes_to_gb(network.bytes_recv), "GiB")
    print("Packets Sent:", network.packets_sent)
    print("Packets Received:", network.packets_recv)


def main():
    print("=" * 50)
    print("SYSTEM PERFORMANCE MONITOR")
    print(f"Version: {settings.APP_VERSION}")
    print("=" * 50)

    show_system_info()
    show_cpu_info()
    show_memory_info()
    show_disk_info()
    show_network_info()

    print("\n" + "=" * 50)
    print("System monitoring completed successfully!")
    print("=" * 50)


if __name__ == "__main__":
    main()
