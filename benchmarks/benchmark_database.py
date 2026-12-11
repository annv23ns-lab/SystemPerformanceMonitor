
import csv
import time
import math
import statistics

from pathlib import Path

from config.settings import settings
from database.connection import DatabaseConnection
from database.repository import MonitoringRepository
from services.monitor_service import MonitorService
from services.database_writer import DatabaseWriter


DURATION = 60
REPEATS = 3

OUTPUT_FILE = Path(
    "benchmarks/database_benchmark_results.csv"
)


def average(values):
    return statistics.mean(values) if values else 0.0


def percentile(values, percent):

    if not values:
        return 0.0

    ordered = sorted(values)

    index = max(
        0,
        math.ceil(len(ordered) * percent / 100) - 1
    )

    return ordered[index]


def run_benchmark(mode, run_number):

    monitor = MonitorService()
    repository = MonitoringRepository()

    writer = (
        DatabaseWriter(repository=repository)
        if mode == "asynchronous"
        else None
    )

    collection_times = []
    blocking_times = []
    database_times = []

    total_samples = 0
    successful_writes = 0
    failed_writes = 0
    dropped_snapshots = 0
    missed_deadlines = 0
    attempted_writes = 0
    pending_snapshots = 0
    writer_stopped = True

    print("-" * 70)
    print(f"Mode: {mode.upper()}")
    print(f"Run: {run_number}/{REPEATS}")
    print(f"Duration: {DURATION} seconds")

    monitor.start()

    try:

        # Warm up the monitoring service
        warmup_deadline = time.monotonic() + 15

        while True:

            snapshot = monitor.get_snapshot()

            if snapshot["process_metadata"]["is_ready"]:
                break

            if time.monotonic() >= warmup_deadline:
                raise RuntimeError(
                    "Process Worker warmup failed"
                )

            time.sleep(0.5)

        if writer is not None:
            writer.start()

        start = time.monotonic()

        next_sample = start
        next_write = start

        while next_sample < start + DURATION:

            sleep_time = next_sample - time.monotonic()

            if sleep_time > 0:
                time.sleep(sleep_time)

            if time.monotonic() >= start + DURATION:
                break

            snapshot = monitor.get_snapshot()

            total_samples += 1

            collection_times.append(
                snapshot["collection_time_ms"]
            )

            now = time.monotonic()

            if now >= next_write:

                attempted_writes += 1

                operation_start = time.perf_counter()

                if mode == "synchronous":

                    try:

                        repository.save_snapshot(snapshot)

                        successful_writes += 1

                        database_times.append(
                            (
                                time.perf_counter()
                                - operation_start
                            ) * 1000
                        )

                    except Exception as error:

                        failed_writes += 1
                        print("Database error:", error)

                else:

                    writer.submit(snapshot)

                blocking_times.append(
                    (
                        time.perf_counter()
                        - operation_start
                    ) * 1000
                )

                while next_write <= now:
                    next_write += settings.DATABASE_INTERVAL

            next_sample += settings.MONITOR_INTERVAL

            finished = time.monotonic()

            if finished > next_sample:
                missed_deadlines += 1

                while next_sample <= finished:
                    next_sample += settings.MONITOR_INTERVAL

    finally:

        try:

            if writer is not None:
                writer_stopped = writer.stop()

        finally:
            monitor.stop()

    if writer is not None:

        stats = writer.get_statistics()

        successful_writes = stats["successful_writes"]
        failed_writes = stats["failed_writes"]
        dropped_snapshots = stats["dropped_snapshots"]
        pending_snapshots = stats["pending_snapshots"]

        average_database_write = (
            stats["average_write_time_ms"]
        )

    else:

        average_database_write = average(
            database_times
        )

    valid = (
        writer_stopped
        and pending_snapshots == 0
        and failed_writes == 0
        and dropped_snapshots == 0
        and successful_writes == attempted_writes
        and attempted_writes > 0
    )

    result = {
        "mode": mode,
        "run": run_number,
        "duration_seconds": DURATION,

        "monitoring_samples": total_samples,

        "attempted_writes": attempted_writes,
        "successful_writes": successful_writes,
        "failed_writes": failed_writes,
        "dropped_snapshots": dropped_snapshots,
        "pending_snapshots": pending_snapshots,

        "average_collection_ms": round(
            average(collection_times), 4
        ),

        "average_blocking_ms": round(
            average(blocking_times), 4
        ),

        "maximum_blocking_ms": round(
            max(blocking_times, default=0), 4
        ),

        "p95_blocking_ms": round(
            percentile(blocking_times, 95), 4
        ),

        "average_database_write_ms": round(
            average_database_write, 4
        ),

        "missed_deadlines": missed_deadlines,

        "writer_stopped": writer_stopped,
        "valid": valid
    }

    for key, value in result.items():
        print(f"{key}: {value}")

    return result


def save_results(results):

    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(results[0].keys())
        )

        writer.writeheader()
        writer.writerows(results)


def print_summary(results):

    print("=" * 70)
    print("DATABASE BENCHMARK SUMMARY")
    print("=" * 70)

    for mode in ("synchronous", "asynchronous"):

        runs = [
            result for result in results
            if result["mode"] == mode
            and result["valid"]
        ]

        print(f"\nMode: {mode.upper()}")
        print("Valid runs:", len(runs), "/", REPEATS)

        if not runs:
            continue

        metrics = [
            "average_collection_ms",
            "average_blocking_ms",
            "maximum_blocking_ms",
            "p95_blocking_ms",
            "average_database_write_ms",
            "missed_deadlines"
        ]

        for metric in metrics:

            value = average([
                run[metric] for run in runs
            ])

            print(f"{metric}: {value:.4f}")

    print("\nResults saved to:", OUTPUT_FILE)


def main():

    print("=" * 70)
    print("SYSTEM PERFORMANCE MONITOR")
    print("DATABASE PERFORMANCE BENCHMARK")
    print("=" * 70)

    # Initialize the pool before timed measurements
    connection = DatabaseConnection.test_connection()

    if not connection["connected"]:
        raise RuntimeError("MySQL is not connected")

    print("MySQL Version:", connection["server_version"])

    results = []

    for run in range(1, REPEATS + 1):

        # Alternate order to reduce order bias
        modes = (
            ["synchronous", "asynchronous"]
            if run % 2 == 1
            else ["asynchronous", "synchronous"]
        )

        for mode in modes:

            result = run_benchmark(mode, run)

            results.append(result)

            save_results(results)

            if not result["valid"]:
                raise RuntimeError(
                    "Invalid benchmark run; see CSV results"
                )

            time.sleep(2)

    print_summary(results)


if __name__ == "__main__":
    main()
