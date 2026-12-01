import time
import psutil
from core.process_monitor import ProcessMonitor


def bytes_to_mib(value):
    return value / (1024 ** 2)


def print_process_table(processes):

    logical_cores = psutil.cpu_count(logical=True) or 1

    print(
        f"{'PID':<8}"
        f"{'NAME':<28}"
        f"{'CPU %':>10}"
        f"{'RAM %':>10}"
        f"{'RAM MiB':>12}"
    )

    print("-" * 68)

    for process in processes:

        name = process["name"][:25]

        cpu_percent = (
            process["cpu_percent"] / logical_cores
        )

        print(
            f"{process['pid']:<8}"
            f"{name:<28}"
            f"{cpu_percent:>10.2f}"
            f"{process['memory_percent']:>10.2f}"
            f"{bytes_to_mib(process['memory_rss']):>12.2f}"
        )


def main():

    monitor = ProcessMonitor()

    # Tao khoang thoi gian lay mau CPU
    time.sleep(1)

    process_info = monitor.get_process_info(limit=10)

    print("=" * 68)
    print("PROCESS MONITOR TEST")
    print("=" * 68)

    print(
        "Total Processes:",
        process_info["total_processes"]
    )

    print(
        "Collected Processes:",
        process_info["collected_processes"]
    )

    print("\n[1] TOP 10 PROCESSES BY CPU")
    print_process_table(process_info["top_cpu"])

    print("\n[2] TOP 10 PROCESSES BY MEMORY")
    print_process_table(process_info["top_memory"])

    print("\n" + "=" * 68)
    print("Process monitoring completed successfully!")
    print("=" * 68)


if __name__ == "__main__":
    main()
