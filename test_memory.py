from core.memory_monitor import MemoryMonitor


def bytes_to_gib(value):
    return round(value / (1024 ** 3), 2)


def main():
    monitor = MemoryMonitor()
    memory_info = monitor.get_memory_info()

    ram = memory_info["ram"]
    swap = memory_info["swap"]

    print("=" * 50)
    print("MEMORY MONITOR TEST")
    print("=" * 50)

    print("\n[1] RAM INFORMATION")
    print("-" * 50)

    print("Total RAM:", bytes_to_gib(ram["total"]), "GiB")
    print("Used RAM:", bytes_to_gib(ram["used"]), "GiB")
    print("Available RAM:", bytes_to_gib(ram["available"]), "GiB")
    print("Free RAM:", bytes_to_gib(ram["free"]), "GiB")
    print("RAM Usage:", ram["usage_percent"], "%")

    print("\n[2] SWAP INFORMATION")
    print("-" * 50)

    print("Total Swap:", bytes_to_gib(swap["total"]), "GiB")
    print("Used Swap:", bytes_to_gib(swap["used"]), "GiB")
    print("Free Swap:", bytes_to_gib(swap["free"]), "GiB")
    print("Swap Usage:", swap["usage_percent"], "%")

    print("\n" + "=" * 50)
    print("Memory monitoring completed successfully!")
    print("=" * 50)


if __name__ == "__main__":
    main()
