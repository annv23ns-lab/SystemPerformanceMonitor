
from database.connection import DatabaseConnection


class HistoricalRepository:
    """Retrieve historical system monitoring data."""

    @staticmethod
    def _fetch_all(sql, params=()):

        with DatabaseConnection.transaction() as conn:

            cursor = conn.cursor(dictionary=True)

            try:
                cursor.execute(sql, params)
                return cursor.fetchall()

            finally:
                cursor.close()

    @staticmethod
    def _fetch_one(sql, params=()):

        with DatabaseConnection.transaction() as conn:

            cursor = conn.cursor(dictionary=True)

            try:
                cursor.execute(sql, params)
                return cursor.fetchone()

            finally:
                cursor.close()

    def get_systems(self):

        sql = """
            SELECT *
            FROM systems
            ORDER BY hostname
        """

        return self._fetch_all(sql)

    def get_latest_snapshot(self, system_id):

        sql = """
            SELECT *
            FROM monitoring_snapshots
            WHERE system_id = %s
            ORDER BY collected_at DESC, snapshot_id DESC
            LIMIT 1
        """

        return self._fetch_one(sql, (system_id,))

    def get_snapshot_count(self, system_id):

        sql = """
            SELECT COUNT(*) AS total
            FROM monitoring_snapshots
            WHERE system_id = %s
        """

        result = self._fetch_one(
            sql, (system_id,)
        )

        return result["total"]

    def get_cpu_history(
        self, system_id, start_time, end_time
    ):

        sql = """
            SELECT
                s.snapshot_id,
                s.collected_at,
                c.usage_percent,
                c.frequency_current_mhz,
                c.physical_cores,
                c.logical_cores
            FROM monitoring_snapshots s
            INNER JOIN cpu_metrics c
                ON s.snapshot_id = c.snapshot_id
            WHERE s.system_id = %s
                AND s.collected_at BETWEEN %s AND %s
            ORDER BY s.collected_at, s.snapshot_id
        """

        return self._fetch_all(
            sql,
            (system_id, start_time, end_time)
        )

    def get_memory_history(
        self, system_id, start_time, end_time
    ):

        sql = """
            SELECT
                s.snapshot_id,
                s.collected_at,
                m.ram_total,
                m.ram_used,
                m.ram_available,
                m.ram_usage_percent,
                m.swap_total,
                m.swap_used,
                m.swap_usage_percent
            FROM monitoring_snapshots s
            INNER JOIN memory_metrics m
                ON s.snapshot_id = m.snapshot_id
            WHERE s.system_id = %s
                AND s.collected_at BETWEEN %s AND %s
            ORDER BY s.collected_at, s.snapshot_id
        """

        return self._fetch_all(
            sql,
            (system_id, start_time, end_time)
        )

    def get_disk_history(
        self, system_id, start_time, end_time,
        mountpoint=None
    ):

        sql = """
            SELECT
                s.snapshot_id,
                s.collected_at,
                d.device,
                d.mountpoint,
                d.total_bytes,
                d.used_bytes,
                d.free_bytes,
                d.usage_percent
            FROM monitoring_snapshots s
            INNER JOIN disk_metrics d
                ON s.snapshot_id = d.snapshot_id
            WHERE s.system_id = %s
                AND s.collected_at BETWEEN %s AND %s
        """

        params = [
            system_id, start_time, end_time
        ]

        if mountpoint is not None:
            sql += " AND d.mountpoint = %s"
            params.append(mountpoint)

        sql += """
            ORDER BY s.collected_at,
                     s.snapshot_id,
                     d.mountpoint
        """

        return self._fetch_all(
            sql, tuple(params)
        )

    def get_network_history(
        self, system_id, start_time, end_time
    ):

        sql = """
            SELECT
                s.snapshot_id,
                s.collected_at,
                n.upload_speed,
                n.download_speed,
                n.total_sent,
                n.total_received,
                n.packets_sent,
                n.packets_received
            FROM monitoring_snapshots s
            INNER JOIN network_metrics n
                ON s.snapshot_id = n.snapshot_id
            WHERE s.system_id = %s
                AND s.collected_at BETWEEN %s AND %s
            ORDER BY s.collected_at, s.snapshot_id
        """

        return self._fetch_all(
            sql,
            (system_id, start_time, end_time)
        )

    def get_process_history(
        self, system_id, start_time, end_time,
        process_name=None
    ):

        sql = """
            SELECT
                s.snapshot_id,
                s.collected_at,
                s.process_updated_at,
                p.pid,
                p.name,
                p.cpu_percent,
                p.memory_percent,
                p.memory_rss,
                p.is_top_cpu,
                p.is_top_memory
            FROM monitoring_snapshots s
            INNER JOIN process_metrics p
                ON s.snapshot_id = p.snapshot_id
            WHERE s.system_id = %s
                AND s.collected_at BETWEEN %s AND %s
        """

        params = [
            system_id, start_time, end_time
        ]

        if process_name is not None:
            sql += " AND p.name = %s"
            params.append(process_name)

        sql += """
            ORDER BY s.collected_at,
                     s.snapshot_id,
                     p.cpu_percent DESC
        """

        return self._fetch_all(
            sql, tuple(params)
        )
