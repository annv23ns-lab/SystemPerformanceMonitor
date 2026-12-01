import psutil


class CPUMonitor:

    def __init__(self):
        self.physical_cores = psutil.cpu_count(logical=False)
        self.logical_cores = psutil.cpu_count(logical=True)

        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)

    def get_usage(self):
        return psutil.cpu_percent(interval=None)

    def get_per_core_usage(self):
        return psutil.cpu_percent(
            interval=None,
            percpu=True
        )

    def get_frequency(self):
        frequency = psutil.cpu_freq()

        if frequency is None:
            return {
                "current": None,
                "min": None,
                "max": None
            }

        return {
            "current": frequency.current,
            "min": frequency.min,
            "max": frequency.max
        }

    def get_cpu_info(self):
        return {
            "physical_cores": self.physical_cores,
            "logical_cores": self.logical_cores,
            "usage_percent": self.get_usage(),
            "per_core_usage": self.get_per_core_usage(),
            "frequency": self.get_frequency()
        }
