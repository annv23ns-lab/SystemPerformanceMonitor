"""Read-only integration smoke test; run manually from the project root."""

import argparse
from datetime import datetime, timedelta, timezone

from services.analytics_service import AnalyticsService, MetricStatistics


def utc_naive(value):
    """Interpret offset-free input as UTC; normalize explicit offsets to UTC."""
    try:
        dt = datetime.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Expected ISO-8601 datetime") from exc
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def print_statistics(results, prefix=""):
    for key, value in results.items():
        name = f"{prefix}.{key}" if prefix else key
        if isinstance(value, MetricStatistics):
            print(f"{name} [{value.unit}]")
            print(f"  Valid: {value.sample_count} | Invalid/unavailable: {value.invalid_samples}")
            for field in ("minimum", "maximum", "mean", "median", "p95", "standard_deviation"):
                number = getattr(value, field)
                formatted = "N/A" if number is None else f"{number:.4f}"
                print(f"  {field:20s}: {formatted}")
        else:
            print_statistics(value, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system-id", type=int, default=1)
    parser.add_argument("--start", type=utc_naive, help="Inclusive UTC ISO-8601 start")
    parser.add_argument("--end", type=utc_naive, help="Inclusive UTC ISO-8601 end")
    args = parser.parse_args()
    if args.system_id <= 0:
        parser.error("system-id must be positive")
    if (args.start is None) != (args.end is None):
        parser.error("provide both --start and --end, or neither")
    end = args.end if args.end is not None else datetime.now(timezone.utc).replace(tzinfo=None)
    start = args.start if args.start is not None else end - timedelta(days=1)
    if not timedelta(0) < end - start <= timedelta(days=7):
        parser.error("time range must be positive and no longer than seven days")

    from database.historical_repository import HistoricalRepository

    repository = HistoricalRepository()
    records = {
        "cpu": repository.get_cpu_history(args.system_id, start, end),
        "memory": repository.get_memory_history(args.system_id, start, end),
        "disk": repository.get_disk_history(args.system_id, start, end),
        "network": repository.get_network_history(args.system_id, start, end),
    }
    print("=" * 65)
    print("RESOURCE STATISTICS INTEGRATION TEST (READ ONLY)")
    print("=" * 65)
    print(f"System ID: {args.system_id}")
    print(f"UTC range: {start.isoformat()} to {end.isoformat()}")
    for name, rows in records.items():
        print(f"{name.capitalize()} records: {len(rows)}")
    results = AnalyticsService.resource_statistics(**records)
    print("-" * 65)
    print_statistics(results)
    print("-" * 65)
    required = (results["cpu"], results["memory"]["ram"], results["disk"]["aggregate"])
    if not all(stat.sample_count for stat in required):
        print("No valid samples for one or more required metrics; check the range and data.")
        return 2
    print("Statistics calculated successfully. No database writes requested.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
