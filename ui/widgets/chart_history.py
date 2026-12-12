"""Bounded chart-only history, independent of Qt rendering."""
from collections import deque
from dataclasses import dataclass
import math


@dataclass(frozen=True, slots=True)
class ChartSample:
    cpu: float
    ram: float
    swap: float
    read: float
    write: float
    download: float
    upload: float
    per_core: tuple


def number(value):
    return float(value) if value is not None else math.nan


class ChartHistory:
    """Store numeric samples only; never retain process lists or snapshots."""

    def __init__(self, max_points=60):
        if max_points < 2:
            raise ValueError("max_points must be at least 2")
        self.samples = deque(maxlen=max_points)

    def append(self, snapshot):
        cpu = snapshot["cpu"]
        memory = snapshot["memory"]
        swap = memory["swap"]
        disk_io = snapshot["disk"].get("io") or {}
        network_io = snapshot["network"].get("io") or {}
        self.samples.append(ChartSample(
            cpu=number(cpu["usage_percent"]),
            ram=number(memory["ram"]["usage_percent"]),
            swap=(number(swap["usage_percent"]) if swap["total"] > 0 else math.nan),
            read=number(disk_io.get("read_speed")) / (1024 ** 2),
            write=number(disk_io.get("write_speed")) / (1024 ** 2),
            download=number(network_io.get("download_speed")) / (1024 ** 2),
            upload=number(network_io.get("upload_speed")) / (1024 ** 2),
            per_core=tuple(number(v) for v in (cpu.get("per_core_usage") or [])),
        ))

    def restore_series(self, chart, series_name, attribute):
        # Reuse the existing RealtimeChart deque and render exactly once.
        series = chart.series[series_name]
        series.clear()
        series.extend(getattr(sample, attribute) for sample in self.samples)
        chart.refresh_series(series_name)

    def restore(self, page_name, page):
        """Replace chart history after activation, without replaying widgets."""
        if not self.samples:
            return
        if page_name == "Overview":
            self.restore_series(page.chart, "CPU", "cpu")
            self.restore_series(page.chart, "Memory", "ram")
        elif page_name == "CPU":
            self.restore_series(page.total_chart, "CPU", "cpu")
            for index, chart in enumerate(page.core_charts):
                values = [
                    sample.per_core[index] if index < len(sample.per_core) else math.nan
                    for sample in self.samples
                ]
                chart.values.clear()
                # update_usage appends the newest value and refreshes the curve.
                # Missing historical cores remain NaN, rather than fake zeroes.
                chart.values.extend(
                    max(0.0, min(100.0, v)) if math.isfinite(v) else math.nan
                    for v in values[:-1]
                )
                if math.isfinite(values[-1]):
                    chart.update_usage(values[-1])
                else:
                    # Keep the missing sample as a gap, not a measured zero.
                    chart.values.append(math.nan)
                    import numpy as np
                    y = np.asarray(chart.values, dtype=float)
                    chart.curve.setData(np.arange(-len(y) + 1, 1), y)
                    chart.value_label.setText("N/A")
        elif page_name == "Memory":
            self.restore_series(page.chart, "RAM", "ram")
            self.restore_series(page.chart, "Swap", "swap")
        elif page_name == "Disk":
            self.restore_series(page.chart, "Read", "read")
            self.restore_series(page.chart, "Write", "write")
        elif page_name == "Network":
            self.restore_series(page.chart, "Download", "download")
            self.restore_series(page.chart, "Upload", "upload")
