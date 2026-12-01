import psutil


class MemoryMonitor:

    def get_ram_info(self):
        memory = psutil.virtual_memory()

        return {
            "total": memory.total,
            "used": memory.used,
            "available": memory.available,
            "free": memory.free,
            "usage_percent": memory.percent
        }

    def get_swap_info(self):
        swap = psutil.swap_memory()

        return {
            "total": swap.total,
            "used": swap.used,
            "free": swap.free,
            "usage_percent": swap.percent
        }

    def get_memory_info(self):
        return {
            "ram": self.get_ram_info(),
            "swap": self.get_swap_info()
        }
