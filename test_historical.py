
from datetime import datetime, timedelta, timezone

from database.historical_repository import HistoricalRepository


def main():

    print("=" * 70)
    print("HISTORICAL DATA QUERY TEST")
    print("=" * 70)

    repository = HistoricalRepository()

    systems = repository.get_systems()

    print("Total Systems:", len(systems))

    if not systems:
        raise RuntimeError("No systems found")

    system = systems[0]
    system_id = system["system_id"]

    print("System ID:", system_id)
    print("Hostname:", system["hostname"])

    total = repository.get_snapshot_count(
        system_id
    )

    print("Total Snapshots:", total)

    latest = repository.get_latest_snapshot(
        system_id
    )

    if latest is None:
        raise RuntimeError("No snapshots found")

    print("Latest Snapshot ID:", latest["snapshot_id"])
    print("Latest Snapshot Time:", latest["collected_at"])

    end_time = datetime.now(
        timezone.utc
    ).replace(tzinfo=None)

    start_time = end_time - timedelta(days=1)

    cpu = repository.get_cpu_history(
        system_id, start_time, end_time
    )

    memory = repository.get_memory_history(
        system_id, start_time, end_time
    )

    disk = repository.get_disk_history(
        system_id, start_time, end_time
    )

    network = repository.get_network_history(
        system_id, start_time, end_time
    )

    processes = repository.get_process_history(
        system_id, start_time, end_time
    )

    print("-" * 70)
    print("HISTORICAL RECORDS")
    print("-" * 70)

    print("CPU Records:", len(cpu))
    print("Memory Records:", len(memory))
    print("Disk Records:", len(disk))
    print("Network Records:", len(network))
    print("Process Records:", len(processes))

    assert len(cpu) > 0
    assert len(cpu) == len(memory) == len(network)
    assert len(disk) > 0
    assert len(processes) > 0

    print("-" * 70)
    print("LATEST CPU DATA")
    print(cpu[-1])

    print("-" * 70)
    print("LATEST MEMORY DATA")
    print(memory[-1])

    print("-" * 70)
    print("LATEST NETWORK DATA")
    print(network[-1])

    print("=" * 70)
    print("Historical data query test completed!")
    print("=" * 70)


if __name__ == "__main__":
    main()
