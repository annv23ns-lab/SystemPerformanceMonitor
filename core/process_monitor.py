import psutil
from datetime import datetime


class ProcessMonitor:

    def __init__(self):
        self.process_cache = {}

        # Khoi tao bo dem CPU cua cac tien trinh
        for process in psutil.process_iter():
            try:
                process.cpu_percent(interval=None)

                key = (process.pid, process.create_time())
                self.process_cache[key] = process

            except (psutil.NoSuchProcess,
                    psutil.AccessDenied,
                    psutil.ZombieProcess):
                continue

    def get_processes(self):
        processes = []
        current_cache = {}

        for process in psutil.process_iter():
            try:
                with process.oneshot():

                    key = (process.pid, process.create_time())

                    cached_process = self.process_cache.get(
                        key, process
                    )

                    cpu_usage = cached_process.cpu_percent(
                        interval=None
                    )

                    memory_info = process.memory_info()

                    process_data = {
                        "pid": process.pid,
                        "name": process.name(),
                        "cpu_percent": cpu_usage,
                        "memory_percent": process.memory_percent(),
                        "memory_rss": memory_info.rss,
                        "status": process.status(),
                        "threads": process.num_threads(),
                        "create_time": process.create_time()
                    }

                    processes.append(process_data)
                    current_cache[key] = cached_process

            except (psutil.NoSuchProcess,
                    psutil.AccessDenied,
                    psutil.ZombieProcess):
                continue

        self.process_cache = current_cache

        return processes

    def get_top_cpu(self, processes, limit=10):

        active_processes = [
            process for process in processes
            if process["pid"] != 0
        ]

        return sorted(
            active_processes,
            key=lambda process: process["cpu_percent"],
            reverse=True
        )[:limit]

    def get_top_memory(self, processes, limit=10):
        return sorted(
            processes,
            key=lambda process: process["memory_rss"],
            reverse=True
        )[:limit]

    def get_process_count(self):
        return len(psutil.pids())

    def get_process_info(self, limit=10):
        processes = self.get_processes()

        return {
            "total_processes": self.get_process_count(),
            "collected_processes": len(processes),
            "processes": processes,
            "top_cpu": self.get_top_cpu(processes, limit),
            "top_memory": self.get_top_memory(processes, limit)
        }
