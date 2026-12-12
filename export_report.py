"""Generate a historical report and export to a new CSV or XLSX file."""
import argparse
from pathlib import Path
from datetime import datetime, timedelta, timezone
from generate_report import parse_time
from services.report_service import ReportService
from services.report_export import ReportExporter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--system-id', type=int, default=1)
    parser.add_argument('--start', type=parse_time)
    parser.add_argument('--end', type=parse_time)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if (args.start is None) != (args.end is None):
        parser.error('Provide both start and end, or neither')
    if args.output.suffix.lower() not in ('.csv', '.xlsx'):
        parser.error('Output must be .csv or .xlsx')
    end = args.end or datetime.now(timezone.utc).replace(tzinfo=None)
    start = args.start or end - timedelta(days=1)
    try:
        if args.output.exists():
            raise FileExistsError(args.output)
        from database.historical_repository import HistoricalRepository
        from database.alert_repository import AlertRepository
        report = ReportService(HistoricalRepository(), AlertRepository()).generate(args.system_id, start, end)
        ReportExporter.export(report, args.output)
    except Exception as exc:
        print(f'Export failed ({type(exc).__name__}). Check range, database, output path and Excel dependency.')
        return 1
    print(f'Exported {args.output} | {len(report.metrics)} metric series | {report.alerts.event_count} alert events included')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
