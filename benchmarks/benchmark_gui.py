
import argparse
import csv
import math
import time
import subprocess
import sys

from pathlib import Path
from statistics import mean
from datetime import datetime

import psutil

from PySide6.QtCore import QTimer, Qt, Slot, QDateTime

from ui.app import create_application
from ui.main_window import MainWindow


SCENARIOS = {
    "overview": 0,
    "cpu": 1,
    "processes": 5,
    "history": 6,
    "navigation": 0,
}


def average(values):

    return round(mean(values), 4) if values else 0.0


def maximum(values):

    return round(max(values), 4) if values else 0.0


def percentile(values, percent):

    if not values:
        return 0.0

    ordered = sorted(values)

    index = max(
        0,
        math.ceil(len(ordered) * percent / 100) - 1
    )

    return round(ordered[index], 4)


class BenchmarkWindow(MainWindow):
    """Instrument the existing GUI without changing production code."""

    def __init__(self):

        self.recording = False

        self.collection_times = []
        self.gui_update_times = []
        self.process_table_times = []
        self.snapshot_intervals = []
        self.history_query_times = []

        self.previous_snapshot_time = None
        self.history_query_started = None

        self.display_errors = 0
        self.history_errors = 0

        super().__init__()

        self.instrument_process_table()
        self.instrument_history()

    def instrument_process_table(self):

        table = self.process_page.table

        original_refresh = table.refresh_table

        def measured_refresh(*args, **kwargs):

            started = time.perf_counter()

            try:

                return original_refresh(
                    *args, **kwargs
                )

            finally:

                if self.recording:

                    elapsed = (
                        time.perf_counter() - started
                    ) * 1000

                    self.process_table_times.append(
                        elapsed
                    )

        table.refresh_table = measured_refresh

    def instrument_history(self):

        self.history_page.controller.finished.connect(
            self.on_history_benchmark_finished
        )

        self.history_page.controller.error_occurred.connect(
            self.on_history_benchmark_error
        )

    @Slot(dict)
    def on_snapshot_ready(self, snapshot):

        started = time.perf_counter()

        super().on_snapshot_ready(snapshot)

        if not self.recording:
            return

        elapsed = (
            time.perf_counter() - started
        ) * 1000

        self.gui_update_times.append(elapsed)

        self.collection_times.append(
            snapshot.get("collection_time_ms", 0)
        )

        if self.previous_snapshot_time is not None:

            interval = (
                started - self.previous_snapshot_time
            ) * 1000

            self.snapshot_intervals.append(interval)

        self.previous_snapshot_time = started

        if self._display_error:

            self.display_errors += 1

    def benchmark_history_query(self):

        if self.history_page.is_busy():
            return

        if not self.history_page.system_selector.count():
            return

        self.history_query_started = time.perf_counter()

        self.history_page.load_history()

    @Slot()
    def on_history_benchmark_finished(self):

        if self.history_query_started is None:
            return

        elapsed = (
            time.perf_counter()
            - self.history_query_started
        ) * 1000

        if self.recording:

            self.history_query_times.append(elapsed)

        self.history_query_started = None

    @Slot(str)
    def on_history_benchmark_error(self, message):

        if self.recording:

            self.history_errors += 1


class GUIBenchmark:
    """Measure GUI performance for one scenario."""

    def __init__(self, app, args):

        self.app = app
        self.args = args

        self.window = BenchmarkWindow()

        self.process = psutil.Process()

        self.logical_cores = (
            psutil.cpu_count(logical=True) or 1
        )

        self.cpu_samples = []
        self.normalized_cpu_samples = []
        self.memory_samples = []
        self.event_loop_delays = []

        self.started = None
        self.shutdown_started = None
        self.shutdown_time_ms = None

        self.database_start = {}

        self.navigation_count = 0
        self.last_event_time = None

        self.scenario = args.scenario

        self.sample_timer = QTimer()
        self.sample_timer.setInterval(1000)

        self.sample_timer.timeout.connect(
            self.sample_process
        )

        self.event_timer = QTimer()

        self.event_timer.setTimerType(
            Qt.TimerType.PreciseTimer
        )

        self.event_timer.setInterval(100)

        self.event_timer.timeout.connect(
            self.measure_event_loop
        )

        self.action_timer = QTimer()

        self.action_timer.timeout.connect(
            self.perform_scenario_action
        )

        self.app.aboutToQuit.connect(
            self.on_application_quit
        )

    def start(self):

        print("=" * 72)
        print("GUI PERFORMANCE BENCHMARK")
        print("=" * 72)

        print("Stage:", self.args.stage)
        print("Scenario:", self.scenario)
        print("Run:", self.args.run_number)
        print("Duration:", self.args.duration)
        print("Warm-up:", self.args.warmup)

        self.window.showMaximized()

        self.window.change_page(
            SCENARIOS[self.scenario]
        )

        if self.scenario == "processes":

            self.window.process_page.mode_selector.setCurrentIndex(
                0
            )

        if self.scenario == "history":

            self.configure_history_range()

        QTimer.singleShot(
            self.args.warmup * 1000,
            self.begin_measurement
        )

    def configure_history_range(self):

        page = self.window.history_page

        custom_index = page.range_selector.findText(
            "Custom"
        )

        page.range_selector.setCurrentIndex(
            custom_index
        )

        start_time = datetime.fromisoformat(
            self.args.history_start
        )

        end_time = datetime.fromisoformat(
            self.args.history_end
        )

        page.start_input.setDateTime(
            QDateTime.fromMSecsSinceEpoch(
                int(start_time.timestamp() * 1000)
            )
        )

        page.end_input.setDateTime(
            QDateTime.fromMSecsSinceEpoch(
                int(end_time.timestamp() * 1000)
            )
        )

    def begin_measurement(self):

        print("Warm-up completed.")
        print("Measurement started.")

        self.database_start = dict(
            self.window.latest_database_statistics
        )

        self.process.cpu_percent(interval=None)

        self.started = time.perf_counter()
        self.last_event_time = self.started

        self.window.recording = True

        self.sample_timer.start()
        self.event_timer.start()

        if self.scenario == "history":

            self.action_timer.setInterval(10000)

            self.perform_scenario_action()

            self.action_timer.start()

        elif self.scenario == "navigation":

            self.action_timer.setInterval(5000)

            self.action_timer.start()

        QTimer.singleShot(
            self.args.duration * 1000,
            self.finish_measurement
        )

    def sample_process(self):

        cpu = self.process.cpu_percent(
            interval=None
        )

        memory = (
            self.process.memory_info().rss
            / (1024 ** 2)
        )

        normalized = cpu / self.logical_cores

        self.cpu_samples.append(cpu)

        self.normalized_cpu_samples.append(
            normalized
        )

        self.memory_samples.append(memory)

        elapsed = (
            time.perf_counter() - self.started
        )

        if len(self.cpu_samples) % 10 == 0:

            print(
                f"[{elapsed:6.1f}s] | "
                f"CPU: {normalized:6.2f}% | "
                f"RSS: {memory:7.2f} MiB | "
                f"Samples: "
                f"{len(self.window.collection_times)}",
                flush=True
            )

    def measure_event_loop(self):

        now = time.perf_counter()

        actual_interval = (
            now - self.last_event_time
        ) * 1000

        delay = max(
            0.0,
            actual_interval - 100.0
        )

        self.event_loop_delays.append(delay)

        self.last_event_time = now

    def perform_scenario_action(self):

        if self.scenario == "history":

            self.window.benchmark_history_query()

        elif self.scenario == "navigation":

            pages = [0, 1, 2, 3, 4, 5]

            self.navigation_count += 1

            index = pages[
                self.navigation_count % len(pages)
            ]

            self.window.change_page(index)

    def finish_measurement(self):

        self.window.recording = False

        self.sample_timer.stop()
        self.event_timer.stop()
        self.action_timer.stop()

        self.measurement_duration = (
            time.perf_counter() - self.started
        )

        self.database_end = dict(
            self.window.latest_database_statistics
        )

        print("Measurement completed.")

        self.shutdown_started = time.perf_counter()

        self.window.close()

    def on_application_quit(self):

        if self.shutdown_started is not None:

            self.shutdown_time_ms = (
                time.perf_counter()
                - self.shutdown_started
            ) * 1000

    def database_delta(self, key):

        return (
            self.database_end.get(key, 0)
            - self.database_start.get(key, 0)
        )

    def build_result(self):

        w = self.window

        slow_intervals = sum(
            interval > 1500
            for interval in w.snapshot_intervals
        )

        final_db = w.latest_database_statistics

        database_success = self.database_delta(
            "successful_writes"
        )

        database_failed = self.database_delta(
            "failed_writes"
        )

        database_dropped = self.database_delta(
            "dropped_snapshots"
        )

        final_success = final_db.get(
            "successful_writes", 0
        )

        final_failed = final_db.get(
            "failed_writes", 0
        )

        final_submitted = final_db.get(
            "submitted_snapshots", 0
        )

        final_pending = final_db.get(
            "pending_snapshots", -1
        )

        final_dropped = final_db.get(
            "dropped_snapshots", 0
        )

        writer_stopped = (
            final_db.get("is_running") is False
        )

        history_valid = (
            self.scenario != "history"
            or (
                len(w.history_query_times) > 0
                and w.history_errors == 0
            )
        )

        valid = (
            len(w.collection_times) > 0
            and len(self.cpu_samples) > 0
            and database_success > 0
            and database_failed == 0
            and database_dropped == 0
            and final_failed == 0
            and final_dropped == 0
            and final_pending == 0
            and final_submitted == final_success
            and writer_stopped
            and w.display_errors == 0
            and history_valid
            and self.shutdown_time_ms is not None
        )

        return {
            "stage": self.args.stage,

            "scenario": self.scenario,

            "run": self.args.run_number,

            "duration_seconds": round(
                self.measurement_duration, 3
            ),

            "cpu_samples": len(self.cpu_samples),

            "monitoring_samples": len(
                w.collection_times
            ),

            "average_app_cpu_raw": average(
                self.cpu_samples
            ),

            "average_app_cpu_normalized": average(
                self.normalized_cpu_samples
            ),

            "peak_app_cpu_normalized": maximum(
                self.normalized_cpu_samples
            ),

            "average_rss_mib": average(
                self.memory_samples
            ),

            "peak_rss_mib": maximum(
                self.memory_samples
            ),

            "average_collection_ms": average(
                w.collection_times
            ),

            "p95_collection_ms": percentile(
                w.collection_times, 95
            ),

            "average_gui_update_ms": average(
                w.gui_update_times
            ),

            "p95_gui_update_ms": percentile(
                w.gui_update_times, 95
            ),

            "maximum_gui_update_ms": maximum(
                w.gui_update_times
            ),

            "average_event_loop_delay_ms": average(
                self.event_loop_delays
            ),

            "p95_event_loop_delay_ms": percentile(
                self.event_loop_delays, 95
            ),

            "maximum_event_loop_delay_ms": maximum(
                self.event_loop_delays
            ),

            "process_table_updates": len(
                w.process_table_times
            ),

            "average_process_table_update_ms": average(
                w.process_table_times
            ),

            "p95_process_table_update_ms": percentile(
                w.process_table_times, 95
            ),

            "history_queries": len(
                w.history_query_times
            ),

            "average_history_query_ms": average(
                w.history_query_times
            ),

            "p95_history_query_ms": percentile(
                w.history_query_times, 95
            ),

            "history_errors": w.history_errors,

            "navigation_count": self.navigation_count,

            "snapshot_interval_gaps": slow_intervals,

            "display_errors": w.display_errors,

            "database_successful_writes": database_success,

            "database_failed_writes": database_failed,

            "database_dropped_snapshots": database_dropped,

            "database_session_average_write_ms": round(
                final_db.get(
                    "average_write_time_ms", 0
                ),
                4
            ),

            "database_final_pending": final_pending,

            "database_writer_stopped": writer_stopped,

            "shutdown_time_ms": round(
                self.shutdown_time_ms or 0,
                4
            ),

            "valid": valid,
        }


def save_result(result, output):

    output = Path(output)

    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    write_header = (
        not output.exists()
        or output.stat().st_size == 0
    )

    with output.open(
        "a",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(result.keys())
        )

        if write_header:

            writer.writeheader()

        writer.writerow(result)


def run_single(args):

    app = create_application()

    benchmark = GUIBenchmark(app, args)

    benchmark.start()

    exit_code = app.exec()

    if not hasattr(benchmark, "database_end"):

        print("Benchmark interrupted before completion.")

        return 1

    result = benchmark.build_result()

    print("=" * 72)
    print("GUI BENCHMARK RESULT")
    print("=" * 72)

    for key, value in result.items():

        print(f"{key}: {value}")

    save_result(
        result,
        args.output
    )

    print("Results saved to:", args.output)

    if not result["valid"]:

        return 1

    return exit_code


def run_suite(args):

    output = Path(args.output)

    if output.exists():

        print("Output file already exists:", output)
        print("Choose a new output file to avoid mixing runs.")

        return 1

    scenarios = list(SCENARIOS)

    total_runs = (
        len(scenarios) * args.repetitions
    )

    current_run = 0
    invalid_runs = 0

    for repetition in range(
        1, args.repetitions + 1
    ):

        # Rotate scenario order between repetitions.

        offset = (repetition - 1) % len(scenarios)

        ordered = (
            scenarios[offset:]
            + scenarios[:offset]
        )

        for scenario in ordered:

            current_run += 1

            print(
                f"\nRunning {current_run}/{total_runs}: "
                f"{scenario} - repetition {repetition}",
                flush=True
            )

            command = [
                sys.executable,
                "-m",
                "benchmarks.benchmark_gui",

                "--single",

                "--stage",
                args.stage,

                "--scenario",
                scenario,

                "--run-number",
                str(repetition),

                "--duration",
                str(args.duration),

                "--warmup",
                str(args.warmup),

                "--history-start",
                args.history_start,

                "--history-end",
                args.history_end,

                "--output",
                str(output),
            ]

            try:

                completed = subprocess.run(
                    command,
                    timeout=(
                        args.duration
                        + args.warmup
                        + 120
                    )
                )

                if completed.returncode != 0:

                    invalid_runs += 1

            except subprocess.TimeoutExpired:

                invalid_runs += 1

                print(
                    "Benchmark timed out:",
                    scenario
                )

    print("=" * 72)
    print("GUI BENCHMARK SUITE COMPLETED")
    print("=" * 72)

    print("Total runs:", total_runs)
    print("Invalid or failed runs:", invalid_runs)
    print("Results:", output)

    if output.exists():

        print_summary(output)

    return 1 if invalid_runs else 0


def print_summary(output):

    with Path(output).open(
        encoding="utf-8"
    ) as file:

        rows = list(csv.DictReader(file))

    metrics = [
        "average_app_cpu_normalized",
        "average_rss_mib",
        "average_collection_ms",
        "average_gui_update_ms",
        "p95_gui_update_ms",
        "p95_event_loop_delay_ms",
        "average_process_table_update_ms",
        "average_history_query_ms",
        "database_session_average_write_ms",
        "shutdown_time_ms",
    ]

    print("\nBENCHMARK SUMMARY")

    for scenario in SCENARIOS:

        results = [
            row for row in rows
            if row["scenario"] == scenario
            and row["valid"] == "True"
        ]

        print("-" * 72)
        print("Scenario:", scenario.upper())
        print("Valid runs:", len(results))

        for metric in metrics:

            values = [
                float(row[metric])
                for row in results
            ]

            print(
                f"{metric}: {average(values):.4f}"
            )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--single",
        action="store_true"
    )

    parser.add_argument(
        "--stage",
        choices=["baseline", "optimized"],
        default="baseline"
    )

    parser.add_argument(
        "--scenario",
        choices=list(SCENARIOS),
        default="overview"
    )

    parser.add_argument(
        "--duration",
        type=int,
        default=60
    )

    parser.add_argument(
        "--warmup",
        type=int,
        default=10
    )

    parser.add_argument(
        "--repetitions",
        type=int,
        default=3
    )

    parser.add_argument(
        "--run-number",
        type=int,
        default=1
    )

    parser.add_argument(
        "--history-start",
        default="2026-12-11T00:00:00+00:00"
    )

    parser.add_argument(
        "--history-end",
        default="2026-12-11T15:00:00+00:00"
    )

    parser.add_argument(
        "--output",
        default=None
    )

    args = parser.parse_args()

    if args.duration < 15:

        parser.error("Duration must be at least 15 seconds.")

    if args.warmup < 0 or args.repetitions < 1:

        parser.error("Invalid warm-up or repetitions.")

    if args.output is None:

        args.output = (
            f"benchmarks/gui_{args.stage}_results.csv"
        )

    if args.single:

        return run_single(args)

    return run_suite(args)


if __name__ == "__main__":

    sys.exit(main())
