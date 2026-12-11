
import time

from config.settings import settings
from services.monitor_service import MonitorService
from services.database_writer import DatabaseWriter


def main():

    print("=" * 80)
    print("BACKGROUND DATABASE WRITER TEST")
    print("=" * 80)

    monitor = MonitorService()
    writer = DatabaseWriter()

    duration = 30

    total_samples = 0
    missed_deadlines = 0
    submission_times = []

    monitor.start()
    writer.start()

    start_time = time.monotonic()
    next_sample = start_time
    next_write = start_time

    try:

        while time.monotonic() - start_time < duration:

            snapshot = monitor.get_snapshot()

            total_samples += 1

            now = time.monotonic()
            elapsed = now - start_time

            message = (
                f"[{elapsed:05.2f}s] | "
                f"Sample: {total_samples:02d}"
            )

            if now >= next_write:

                submit_start = time.perf_counter()

                accepted = writer.submit(snapshot)

                submit_time = (
                    time.perf_counter()
                    - submit_start
                ) * 1000

                submission_times.append(submit_time)

                message += (
                    f" | Queued: {accepted}"
                    f" | Submit: {submit_time:.2f} ms"
                )

                next_write += settings.DATABASE_INTERVAL

                while next_write <= now:
                    next_write += (
                        settings.DATABASE_INTERVAL
                    )

            else:
                message += " | Monitoring"

            stats = writer.get_statistics()

            message += (
                f" | Saved: "
                f'{stats["successful_writes"]}'
            )

            print(message)

            next_sample += settings.MONITOR_INTERVAL

            sleep_time = (
                next_sample - time.monotonic()
            )

            if sleep_time > 0:
                time.sleep(sleep_time)

            else:
                missed_deadlines += 1

    finally:

        monitor.stop()

        writer_stopped = writer.stop()

    stats = writer.get_statistics()

    average_submit = (
        sum(submission_times)
        / len(submission_times)
        if submission_times
        else 0.0
    )

    print("=" * 80)
    print("BACKGROUND WRITER SUMMARY")
    print("=" * 80)

    print("Monitoring Samples:", total_samples)

    print(
        "Submitted Snapshots:",
        stats["submitted_snapshots"]
    )

    print(
        "Successful Writes:",
        stats["successful_writes"]
    )

    print(
        "Failed Writes:",
        stats["failed_writes"]
    )

    print(
        "Dropped Snapshots:",
        stats["dropped_snapshots"]
    )

    print(
        "Pending Snapshots:",
        stats["pending_snapshots"]
    )

    print(
        f"Average Submit Time: "
        f"{average_submit:.2f} ms"
    )

    print(
        f"Average Database Write: "
        f'{stats["average_write_time_ms"]:.2f} ms'
    )

    print("Missed Deadlines:", missed_deadlines)

    print(
        "Process Worker Running:",
        monitor.process_worker.is_running()
    )

    print(
        "Database Writer Running:",
        writer.is_running()
    )

    print("=" * 80)

    if (
        not writer_stopped
        or stats["submitted_snapshots"] == 0
        or stats["failed_writes"] > 0
        or stats["dropped_snapshots"] > 0
        or stats["pending_snapshots"] > 0
        or stats["successful_writes"]
        != stats["submitted_snapshots"]
    ):
        raise SystemExit(
            "Background writer test failed"
        )

    print("Background writer test completed!")


if __name__ == "__main__":
    main()
