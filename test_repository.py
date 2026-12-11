
import time

from database.connection import DatabaseConnection
from database.repository import MonitoringRepository
from services.monitor_service import MonitorService


def main():

    print("=" * 60)
    print("DATABASE REPOSITORY TEST")
    print("=" * 60)

    monitor = MonitorService()
    repository = MonitoringRepository()

    monitor.start()

    try:
        print("Waiting for Process Worker...")

        deadline = time.monotonic() + 15

        while time.monotonic() < deadline:
            snapshot = monitor.get_snapshot()

            if snapshot["process_metadata"]["is_ready"]:
                break

            time.sleep(0.5)

        if not snapshot["process_metadata"]["is_ready"]:
            raise RuntimeError(
                "Process Worker is not ready"
            )

        print("Collecting system snapshot...")

        start_time = time.perf_counter()

        snapshot_id = repository.save_snapshot(
            snapshot
        )

        elapsed = (
            time.perf_counter() - start_time
        ) * 1000

        print("Snapshot ID:", snapshot_id)
        print(f"Database write time: {elapsed:.2f} ms")

        tables = [
            "cpu_metrics",
            "memory_metrics",
            "disk_metrics",
            "disk_io_metrics",
            "network_metrics",
            "process_metrics"
        ]

        print("\nVerifying saved records:")
        print("-" * 60)

        with DatabaseConnection.transaction() as conn:

            cursor = conn.cursor()

            try:
                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM monitoring_snapshots
                    WHERE snapshot_id = %s
                    """,
                    (snapshot_id,)
                )

                snapshot_count = cursor.fetchone()[0]

                assert snapshot_count == 1

                print(
                    f"{'monitoring_snapshots':25}"
                    f": {snapshot_count}"
                )

                expected_counts = {
                    "cpu_metrics": 1,
                    "memory_metrics": 1,
                    "disk_metrics": len(
                        snapshot["disk"]["partitions"]
                    ),
                    "disk_io_metrics": 1,
                    "network_metrics": 1,
                    "process_metrics": len({
                        p["pid"]
                        for p in (
                            snapshot["process"]["top_cpu"]
                            + snapshot["process"]["top_memory"]
                        )
                    })
                }

                for table in tables:

                    cursor.execute(
                        f"""
                        SELECT COUNT(*)
                        FROM {table}
                        WHERE snapshot_id = %s
                        """,
                        (snapshot_id,)
                    )

                    count = cursor.fetchone()[0]

                    print(f"{table:25}: {count}")

                    assert count == expected_counts[table], (
                        f"Unexpected row count: {table}"
                    )

            finally:
                cursor.close()

        print("-" * 60)
        print("Repository test completed successfully!")

    finally:
        monitor.stop()

        print(
            "Worker Running:",
            monitor.process_worker.is_running()
        )

        print("=" * 60)


if __name__ == "__main__":
    main()
