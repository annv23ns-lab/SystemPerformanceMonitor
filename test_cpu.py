import time
from pprint import pprint
from core.cpu_monitor import CPUMonitor


def main():
    cpu = CPUMonitor()

    # Cho bộ đếm CPU thời gian lấy mẫu
    time.sleep(1)

    print("=" * 50)
    print("CPU MONITOR TEST")
    print("=" * 50)

    cpu_info = cpu.get_cpu_info()

    pprint(cpu_info)


if __name__ == "__main__":
    main()
