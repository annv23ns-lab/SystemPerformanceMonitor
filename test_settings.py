import time

from config.settings import settings
from services.monitor_service import MonitorService


def main():

    print("=" * 60)
    print("APPLICATION SETTINGS TEST")
    print("=" * 60)

    print("\n[1] APPLICATION")
    print("Name:", settings.APP_NAME)
    print("Version:", settings.APP_VERSION)

    print("\n[2] MONITORING")
    print("Monitor Interval:", settings.MONITOR_INTERVAL, "s")
    print("Database Interval:", settings.DATABASE_INTERVAL, "s")
    print("Top Process Limit:", settings.TOP_PROCESS_LIMIT)

    print("\n[3] ALERT THRESHOLDS")
    print("CPU:", settings.CPU_THRESHOLD, "%")
    print("RAM:", settings.RAM_THRESHOLD, "%")
    print("Disk:", settings.DISK_THRESHOLD, "%")
    print("Swap:", settings.SWAP_THRESHOLD, "%")

    print("\n[4] DISPLAY")
    print("Chart Points:", settings.CHART_MAX_POINTS)
    print(
        "Window Size:",
        settings.WINDOW_WIDTH,
        "x",
        settings.WINDOW_HEIGHT
    )

    monitor = MonitorService()

    for sample in range(1, 4):

        time.sleep(settings.MONITOR_INTERVAL)

        snapshot = monitor.get_snapshot()

        print(f"\n[5] MODULE PERFORMANCE - SAMPLE {sample}")
        print("-" * 60)

        module_times = snapshot[
            "module_collection_time_ms"
        ]

        for name, duration in module_times.items():
            print(f"{name:<15}: {duration:>10.2f} ms")

        print("-" * 60)

        total_time = snapshot["collection_time_ms"]

        print(f"Total Time: {total_time:.2f} ms")

        slowest_module = max(
            module_times,
            key=module_times.get
        )

        print("Slowest Module:", slowest_module)

        if total_time > settings.MONITOR_INTERVAL * 1000:
            print("Status: Collection exceeds interval!")
        else:
            print("Status: Collection completed within interval.")

    print("\n" + "=" * 60)
    print("Settings and performance test completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
