import time
from statistics import mean

from config.settings import settings
from services.monitor_service import MonitorService


def main():

    monitor = MonitorService()

    collection_times = []
    missed_deadlines = 0

    print("=" * 90)
    print("REALTIME SYSTEM MONITORING TEST")
    print("=" * 90)

    print("Monitor Interval:", settings.MONITOR_INTERVAL, "s")
    print("Process Interval:", settings.PROCESS_INTERVAL, "s")
    print("-" * 90)

    monitor.start()

    try:

        # Warm up CPU and I/O counters
        time.sleep(1)

        start_time = time.monotonic()
        next_tick = start_time

        for sample in range(20):

            elapsed = time.monotonic() - start_time

            snapshot = monitor.get_snapshot()

            cpu = snapshot["cpu"]["usage_percent"]

            ram = snapshot["memory"]["ram"][
                "usage_percent"
            ]

            process = snapshot["process"]

            metadata = snapshot["process_metadata"]

            duration = snapshot["collection_time_ms"]

            collection_times.append(duration)

            if metadata["error"]:
                process_status = "ERROR"

            elif metadata["is_ready"]:
                process_status = str(
                    process["collected_processes"]
                )

            else:
                process_status = "Loading"

            print(
                f"[{elapsed:05.2f}s] | "
                f"CPU: {cpu:5.1f}% | "
                f"RAM: {ram:5.1f}% | "
                f"Processes: {process_status:>7} | "
                f"Collection: {duration:8.2f} ms"
            )

            if metadata["error"]:
                print("Process Error:", metadata["error"])

            # Schedule the next monitoring sample
            next_tick += settings.MONITOR_INTERVAL

            remaining = next_tick - time.monotonic()

            if remaining <= 0:

                missed_deadlines += 1

                next_tick = time.monotonic()

            elif sample < 19:

                time.sleep(remaining)

    except KeyboardInterrupt:

        print("\nMonitoring stopped by user.")

    finally:

        monitor.stop()

    print("\n" + "=" * 90)
    print("PERFORMANCE SUMMARY")
    print("=" * 90)

    if collection_times:

        print("Total Samples:", len(collection_times))

        print(
            f"Average Collection: "
            f"{mean(collection_times):.2f} ms"
        )

        print(
            f"Minimum Collection: "
            f"{min(collection_times):.2f} ms"
        )

        print(
            f"Maximum Collection: "
            f"{max(collection_times):.2f} ms"
        )

        print(
            "Missed Deadlines:",
            missed_deadlines
        )

        print(
            "Worker Running:",
            monitor.process_worker.is_running()
        )

    print("=" * 90)
    print("Realtime monitoring test completed!")
    print("=" * 90)


if __name__ == "__main__":
    main()
