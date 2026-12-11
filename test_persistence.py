
import time

from config.settings import settings
from services.monitor_service import MonitorService
from services.persistence_service import PersistenceService


def main():

    print("=" * 80)
    print("MONITORING DATA PERSISTENCE TEST")
    print("=" * 80)

    monitor = MonitorService()
    persistence = PersistenceService()

    duration = 30

    print("Monitor Interval:", settings.MONITOR_INTERVAL)
    print("Database Interval:", persistence.interval)
    print("Test Duration:", duration, "seconds")
    print("-" * 80)

    monitor.start()

    start_time = time.monotonic()
    next_sample_time = start_time

    total_samples = 0
    missed_deadlines = 0

    try:

        while time.monotonic() - start_time < duration:

            snapshot = monitor.get_snapshot()

            total_samples += 1

            previous_failures = persistence.failed_writes

            snapshot_id = persistence.save_if_due(
                snapshot
            )

            elapsed = time.monotonic() - start_time

            message = (
                f"[{elapsed:05.2f}s] | "
                f"Sample: {total_samples:02d}"
            )

            if snapshot_id is not None:

                message += (
                    f" | Saved Snapshot: {snapshot_id}"
                    f" | DB Write: "
                    f"{persistence.last_write_time_ms:.2f} ms"
                )

            elif persistence.failed_writes > previous_failures:

                message += (
                    f" | Database Error: "
                    f"{persistence.last_error}"
                )

            else:

                message += " | Monitoring"

            print(message)

            next_sample_time += settings.MONITOR_INTERVAL

            sleep_time = (
                next_sample_time - time.monotonic()
            )

            if sleep_time > 0:
                time.sleep(sleep_time)

            else:
                missed_deadlines += 1

    finally:

        monitor.stop()

    statistics = persistence.get_statistics()

    print("=" * 80)
    print("PERSISTENCE SUMMARY")
    print("=" * 80)

    print("Total Monitoring Samples:", total_samples)

    print(
        "Successful Database Writes:",
        statistics["successful_writes"]
    )

    print(
        "Failed Database Writes:",
        statistics["failed_writes"]
    )

    print(
        "Average Database Write:",
        f'{statistics["average_write_time_ms"]:.2f} ms'
    )

    print(
        "Last Snapshot ID:",
        statistics["last_snapshot_id"]
    )

    print("Missed Deadlines:", missed_deadlines)

    print(
        "Worker Running:",
        monitor.process_worker.is_running()
    )

    print("=" * 80)

    if (
        statistics["successful_writes"] == 0
        or statistics["failed_writes"] > 0
    ):
        raise SystemExit("Persistence test failed")

    print("Persistence test completed!")


if __name__ == "__main__":
    main()
