import psutil
import time


class DiskMonitor:

    def __init__(self):
        self.previous_io = psutil.disk_io_counters()
        self.previous_time = time.monotonic()

    def get_partitions(self):
        partitions = []

        for partition in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(partition.mountpoint)

                partitions.append({
                    "device": partition.device,
                    "mountpoint": partition.mountpoint,
                    "filesystem": partition.fstype,
                    "total": usage.total,
                    "used": usage.used,
                    "free": usage.free,
                    "usage_percent": usage.percent
                })

            except OSError:
                continue

        return partitions

    def get_io_speed(self):
        current_io = psutil.disk_io_counters()
        current_time = time.monotonic()

        elapsed_time = current_time - self.previous_time

        read_speed = 0.0
        write_speed = 0.0

        if current_io is None:
            return {
                "read_speed": None,
                "write_speed": None,
                "read_count": None,
                "write_count": None,
                "total_read": None,
                "total_write": None
            }

        if self.previous_io is not None and elapsed_time > 0:
            read_speed = max(
                0,
                current_io.read_bytes -
                self.previous_io.read_bytes
            ) / elapsed_time

            write_speed = max(
                0,
                current_io.write_bytes -
                self.previous_io.write_bytes
            ) / elapsed_time

        self.previous_io = current_io
        self.previous_time = current_time

        return {
            "read_speed": read_speed,
            "write_speed": write_speed,
            "read_count": current_io.read_count,
            "write_count": current_io.write_count,
            "total_read": current_io.read_bytes,
            "total_write": current_io.write_bytes
        }

    def get_disk_info(self):
        return {
            "partitions": self.get_partitions(),
            "io": self.get_io_speed()
        }
