import platform
import time
import psutil

from datetime import datetime, timezone

from config.settings import settings

from core.cache import DataCache
from core.cpu_monitor import CPUMonitor
from core.memory_monitor import MemoryMonitor
from core.disk_monitor import DiskMonitor
from core.network_monitor import NetworkMonitor

from services.process_worker import ProcessWorker


class MonitorService:

    def __init__(self):

        # Fast monitoring modules
        self.cpu_monitor = CPUMonitor()
        self.memory_monitor = MemoryMonitor()
        self.disk_monitor = DiskMonitor()
        self.network_monitor = NetworkMonitor()

        # Cache
        self.partition_cache = DataCache(
            settings.PARTITION_INTERVAL
        )

        self._partition_observed_at = None

        self.interface_cache = DataCache(
            settings.NETWORK_INTERFACE_INTERVAL
        )

        # Background worker
        self.process_worker = ProcessWorker()

        # Static system information
        self.system_info = self._load_system_info()

    def _load_system_info(self):

        return {
            "hostname": platform.node(),
            "os": platform.system(),
            "os_release": platform.release(),
            "os_version": platform.version(),
            "architecture": platform.machine(),
            "processor": platform.processor(),
            "boot_time": psutil.boot_time()
        }

    def get_system_info(self):

        system = self.system_info.copy()

        system["uptime_seconds"] = max(
            0,
            int(time.time() - system["boot_time"])
        )

        return system

    def start(self):
        self.process_worker.start()

    def stop(self):
        self.process_worker.stop()

    def measure_module(self, function):

        start_time = time.monotonic()

        result = function()

        elapsed = (
            time.monotonic() - start_time
        ) * 1000

        return result, round(elapsed, 2)

    def get_disk_info(self):

        previous_update = self.partition_cache.last_updated
        partitions = self.partition_cache.get_or_update(
            self.disk_monitor.get_partitions
        )

        if self.partition_cache.last_updated != previous_update:
            self._partition_observed_at = datetime.now(timezone.utc).isoformat()

        return {
            "partitions": partitions,
            "io": self.disk_monitor.get_io_speed()
        }

    def get_network_info(self):

        interfaces = self.interface_cache.get_or_update(
            self.network_monitor.get_interfaces
        )

        return {
            "interfaces": interfaces,
            "io": self.network_monitor.get_network_speed()
        }

    def get_snapshot(self, process_limit=None):

        if process_limit is None:
            process_limit = settings.TOP_PROCESS_LIMIT

        start_time = time.monotonic()

        timestamp = datetime.now(
            timezone.utc
        ).isoformat(timespec="milliseconds")

        system, system_time = self.measure_module(
            self.get_system_info
        )

        cpu, cpu_time = self.measure_module(
            self.cpu_monitor.get_cpu_info
        )

        cpu_source = (datetime.now(timezone.utc).isoformat(), time.monotonic())

        memory, memory_time = self.measure_module(
            self.memory_monitor.get_memory_info
        )

        memory_source = (datetime.now(timezone.utc).isoformat(), time.monotonic())

        disk, disk_time = self.measure_module(
            self.get_disk_info
        )

        network, network_time = self.measure_module(
            self.get_network_info
        )

        worker_snapshot, process_read_time = (
            self.measure_module(
                self.process_worker.get_snapshot
            )
        )

        process_data = worker_snapshot["data"]

        if process_data is not None:

            process_data = {
                **process_data,

                "top_cpu": process_data["top_cpu"][
                    :process_limit
                ],

                "top_memory": process_data["top_memory"][
                    :process_limit
                ]
            }

        else:

            process_data = {
                "total_processes": None,
                "collected_processes": None,
                "processes": [],
                "top_cpu": [],
                "top_memory": []
            }

        snapshot = {
            "timestamp": timestamp,
            "system": system,
            "cpu": cpu,
            "memory": memory,
            "disk": disk,
            "network": network,
            "process": process_data,

            # Capture identities are separate from the snapshot clock.
            "alert_source": {
                "cpu": cpu_source,
                "memory": memory_source,
                "disk": (self._partition_observed_at,
                         self.partition_cache.last_updated),
            },

            "process_metadata": {
                "is_ready":
                    worker_snapshot["data"] is not None,

                "updated_at":
                    worker_snapshot["updated_at"],

                "collection_time_ms":
                    worker_snapshot["collection_time_ms"],

                "error":
                    worker_snapshot["error"]
            },

            "module_collection_time_ms": {
                "system": system_time,
                "cpu": cpu_time,
                "memory": memory_time,
                "disk": disk_time,
                "network": network_time,
                "process": process_read_time
            }
        }

        snapshot["collection_time_ms"] = round(
            (time.monotonic() - start_time) * 1000,
            2
        )

        return snapshot
