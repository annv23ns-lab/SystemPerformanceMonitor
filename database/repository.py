
import json

from datetime import datetime, timezone

from database.connection import DatabaseConnection


class MonitoringRepository:
    """Manage system monitoring data in MySQL."""

    @staticmethod
    def to_mysql_datetime(value):
        """Convert timestamps to UTC MySQL DATETIME."""

        if value is None:
            return None

        if isinstance(value, (int, float)):
            value = datetime.fromtimestamp(
                value, tz=timezone.utc
            )

        elif isinstance(value, str):
            value = datetime.fromisoformat(value)

        if value.tzinfo is not None:
            value = value.astimezone(
                timezone.utc
            ).replace(tzinfo=None)

        return value

    @staticmethod
    def save_system(cursor, system):
        """Insert or update system information."""

        sql = """
            INSERT INTO systems (
                hostname,
                os,
                os_release,
                os_version,
                architecture,
                processor
            )
            VALUES (%s, %s, %s, %s, %s, %s) AS new
            ON DUPLICATE KEY UPDATE
                system_id = LAST_INSERT_ID(system_id),
                os = new.os,
                os_release = new.os_release,
                os_version = new.os_version,
                architecture = new.architecture,
                processor = new.processor
        """

        cursor.execute(sql, (
            system["hostname"],
            system["os"],
            system["os_release"],
            system["os_version"],
            system["architecture"],
            system["processor"]
        ))

        return cursor.lastrowid

    def save_snapshot_record(
        self, cursor, system_id, snapshot
    ):
        """Insert a monitoring snapshot."""

        system = snapshot["system"]
        process = snapshot["process"]
        metadata = snapshot["process_metadata"]

        sql = """
            INSERT INTO monitoring_snapshots (
                system_id,
                collected_at,
                boot_time,
                uptime_seconds,
                collection_time_ms,
                total_processes,
                collected_processes,
                process_is_ready,
                process_updated_at,
                process_collection_time_ms,
                process_error,
                module_collection_times
            )
            VALUES (
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s
            )
        """

        cursor.execute(sql, (
            system_id,
            self.to_mysql_datetime(
                snapshot["timestamp"]
            ),
            self.to_mysql_datetime(
                system["boot_time"]
            ),
            system["uptime_seconds"],
            snapshot["collection_time_ms"],
            process["total_processes"],
            process["collected_processes"],
            metadata["is_ready"],
            self.to_mysql_datetime(
                metadata["updated_at"]
            ),
            metadata["collection_time_ms"],
            metadata["error"],
            json.dumps(
                snapshot["module_collection_time_ms"]
            )
        ))

        return cursor.lastrowid

    @staticmethod
    def save_cpu(cursor, snapshot_id, cpu):
        """Save CPU metrics."""

        frequency = cpu["frequency"]

        sql = """
            INSERT INTO cpu_metrics (
                snapshot_id,
                physical_cores,
                logical_cores,
                usage_percent,
                per_core_usage,
                frequency_current_mhz,
                frequency_min_mhz,
                frequency_max_mhz
            )
            VALUES (
                %s, %s, %s, %s,
                %s, %s, %s, %s
            )
        """

        cursor.execute(sql, (
            snapshot_id,
            cpu["physical_cores"],
            cpu["logical_cores"],
            cpu["usage_percent"],
            json.dumps(cpu["per_core_usage"]),
            frequency["current"],
            frequency["min"],
            frequency["max"]
        ))

    @staticmethod
    def save_memory(cursor, snapshot_id, memory):
        """Save RAM and swap metrics."""

        ram = memory["ram"]
        swap = memory["swap"]

        sql = """
            INSERT INTO memory_metrics (
                snapshot_id,
                ram_total,
                ram_used,
                ram_available,
                ram_free,
                ram_usage_percent,
                swap_total,
                swap_used,
                swap_free,
                swap_usage_percent
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
        """

        cursor.execute(sql, (
            snapshot_id,
            ram["total"],
            ram["used"],
            ram["available"],
            ram["free"],
            ram["usage_percent"],
            swap["total"],
            swap["used"],
            swap["free"],
            swap["usage_percent"]
        ))

    @staticmethod
    def save_disk(cursor, snapshot_id, disk):
        """Save disk partition metrics."""

        sql = """
            INSERT INTO disk_metrics (
                snapshot_id,
                device,
                mountpoint,
                filesystem,
                total_bytes,
                used_bytes,
                free_bytes,
                usage_percent
            )
            VALUES (
                %s, %s, %s, %s,
                %s, %s, %s, %s
            )
        """

        rows = [
            (
                snapshot_id,
                partition["device"],
                partition["mountpoint"],
                partition["filesystem"],
                partition["total"],
                partition["used"],
                partition["free"],
                partition["usage_percent"]
            )
            for partition in disk["partitions"]
        ]

        if rows:
            cursor.executemany(sql, rows)

    @staticmethod
    def save_disk_io(cursor, snapshot_id, io):
        """Save disk read/write metrics."""

        sql = """
            INSERT INTO disk_io_metrics (
                snapshot_id,
                read_speed,
                write_speed,
                read_count,
                write_count,
                total_read,
                total_write
            )
            VALUES (
                %s, %s, %s, %s,
                %s, %s, %s
            )
        """

        cursor.execute(sql, (
            snapshot_id,
            io["read_speed"],
            io["write_speed"],
            io["read_count"],
            io["write_count"],
            io["total_read"],
            io["total_write"]
        ))

    @staticmethod
    def save_network(cursor, snapshot_id, io):
        """Save network traffic metrics."""

        sql = """
            INSERT INTO network_metrics (
                snapshot_id,
                upload_speed,
                download_speed,
                total_sent,
                total_received,
                packets_sent,
                packets_received
            )
            VALUES (
                %s, %s, %s, %s,
                %s, %s, %s
            )
        """

        cursor.execute(sql, (
            snapshot_id,
            io["upload_speed"],
            io["download_speed"],
            io["total_sent"],
            io["total_received"],
            io["packets_sent"],
            io["packets_received"]
        ))

    def save_processes(
        self, cursor, snapshot_id, process
    ):
        """Save unique top CPU and memory processes."""

        processes = {}

        for item in process["top_cpu"]:
            processes[item["pid"]] = {
                **item,
                "is_top_cpu": True,
                "is_top_memory": False
            }

        for item in process["top_memory"]:
            pid = item["pid"]

            if pid in processes:
                processes[pid]["is_top_memory"] = True

            else:
                processes[pid] = {
                    **item,
                    "is_top_cpu": False,
                    "is_top_memory": True
                }

        sql = """
            INSERT INTO process_metrics (
                snapshot_id,
                pid,
                name,
                cpu_percent,
                memory_percent,
                memory_rss,
                status,
                threads,
                create_time,
                is_top_cpu,
                is_top_memory
            )
            VALUES (
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
        """

        rows = [
            (
                snapshot_id,
                item["pid"],
                item["name"],
                item["cpu_percent"],
                item["memory_percent"],
                item["memory_rss"],
                item["status"],
                item["threads"],
                self.to_mysql_datetime(
                    item["create_time"]
                ),
                item["is_top_cpu"],
                item["is_top_memory"]
            )
            for item in processes.values()
        ]

        if rows:
            cursor.executemany(sql, rows)

    def save_snapshot(self, snapshot):
        """Save a complete snapshot atomically."""

        with DatabaseConnection.transaction() as conn:

            cursor = conn.cursor()

            try:
                system_id = self.save_system(
                    cursor,
                    snapshot["system"]
                )

                snapshot_id = self.save_snapshot_record(
                    cursor,
                    system_id,
                    snapshot
                )

                self.save_cpu(
                    cursor,
                    snapshot_id,
                    snapshot["cpu"]
                )

                self.save_memory(
                    cursor,
                    snapshot_id,
                    snapshot["memory"]
                )

                self.save_disk(
                    cursor,
                    snapshot_id,
                    snapshot["disk"]
                )

                self.save_disk_io(
                    cursor,
                    snapshot_id,
                    snapshot["disk"]["io"]
                )

                self.save_network(
                    cursor,
                    snapshot_id,
                    snapshot["network"]["io"]
                )

                self.save_processes(
                    cursor,
                    snapshot_id,
                    snapshot["process"]
                )

                return snapshot_id

            finally:
                cursor.close()
