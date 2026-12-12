"""Export the existing report model, without any database queries or recalculation."""
import csv
import io
from pathlib import Path


NOTES = (
    'Range endpoints are inclusive; timestamps are UTC.',
    'Statistics are sample-weighted; P95 nearest rank; population standard deviation.',
    'Missing values are blank (not zero); bucket coverage is not uptime.',
    'Historical high-load thresholds are fixed analysis defaults, not current alert settings.',
    'Partition trend invalid counts include missing partition observations.',
    'Queries use separate transactions; this is not a single point-in-time database snapshot.',
    'Alert history includes test events if present; no inference of current active state.',
    'If alert history is truncated, alert summary counts are partial (newest events only).',
    'Disk I/O, collection time and process statistics are not included.',
    'System ID is text to preserve large integer identifiers in Excel.',
)


def _stamp(value):
    return None if value is None else value.isoformat(sep=' ') + ' UTC'


def _tables(report):
    """Ordered tables shared by both output formats; no rounding of stored numbers."""
    summary = [
        ('System ID', str(report.system_id), ''),
        ('Start (inclusive)', _stamp(report.start), 'UTC'),
        ('End (inclusive)', _stamp(report.end), 'UTC'),
        ('Generated', _stamp(report.generated_at), 'UTC'),
        ('Bucket duration', report.bucket_seconds, 's'),
        ('Gap threshold', report.max_gap_seconds, 's'),
        ('Confirmation', report.confirmation_samples, 'samples'),
        *[(f'{name} records', count, 'records') for name, count in report.record_counts],
    ]
    fields = ('minimum', 'maximum', 'mean', 'median', 'p95', 'standard_deviation')
    stats, trends = [], []
    for m in report.metrics:
        s = m.statistics
        stats.append((m.name, s.unit, s.sample_count, s.invalid_samples, s.total_samples,
                      *(getattr(s, key) for key in fields)))
        trends.append((m.name, s.unit, m.bucket_count, m.empty_buckets,
                       m.unavailable_buckets, m.trend_invalid_samples,
                       _stamp(m.first_valid_at), _stamp(m.last_valid_at), m.mean_change,
                       m.gap_count, m.longest_gap_seconds,
                       m.high_load_runs if m.historical_threshold is not None else None,
                       m.historical_threshold))
    a = report.alerts
    alerts = [('Events included', a.event_count), ('Truncated', 'Yes' if a.truncated else 'No'),
              *[(f'Type: {k}', v) for k, v in a.by_type],
              *[(f'Severity: {k}', v) for k, v in a.by_severity],
              ('Acknowledged', a.acknowledged), ('Acknowledgeable', a.acknowledgeable),
              ('Distinct episodes represented', a.distinct_episodes)]
    return (
        ('Summary', ('Field', 'Value', 'Unit'), summary),
        ('Statistics', ('Metric', 'Unit', 'Valid samples', 'Invalid samples', 'Total samples',
                        'Minimum', 'Maximum', 'Mean', 'Median', 'P95', 'Population std dev'), stats),
        ('Trends', ('Metric', 'Unit', 'Buckets', 'Empty buckets', 'Without valid data',
                    'Trend invalid samples', 'First valid UTC', 'Last valid UTC', 'Mean change',
                    'Internal gaps', 'Longest gap (s)', 'High-load runs', 'Threshold (%)'), trends),
        ('Alerts', ('Field', 'Value'), alerts),
        ('Notes', ('Note',), [(note,) for note in NOTES]),
    )


def _csv_safe(value):
    # Protect text cells, not genuine negative numeric observations.
    if isinstance(value, str):
        stripped = value.lstrip()
        if value.startswith(('\t', '\r', '\n')) or stripped.startswith(('=', '+', '-', '@', '\uff1d', '\uff0b', '\uff0d', '\uff20')):
            return "'" + value
    return value


def _csv_bytes(report):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(('Section', 'Item', 'Field', 'Unit', 'Value'))
    for section, headers, rows in _tables(report):
        for index, row in enumerate(rows, 1):
            if section == 'Summary':
                entries = [(section, row[0], 'Value', row[2], row[1])]
            elif section == 'Alerts':
                entries = [(section, row[0], 'Value', '', row[1])]
            elif section == 'Notes':
                entries = [(section, str(index), 'Note', '', row[0])]
            else:
                entries = []
                for field, value in zip(headers[2:], row[2:]):
                    unit = ''
                    if field in ('Minimum', 'Maximum', 'Mean', 'Median', 'P95', 'Population std dev', 'Mean change'):
                        unit = row[1]
                    elif field == 'Threshold (%)':
                        unit = '%'
                    elif field == 'Longest gap (s)':
                        unit = 's'
                    entries.append((section, row[0], field, unit, value))
                entries.insert(0, (section, row[0], 'Metric unit', '', row[1]))
            for entry in entries:
                writer.writerow([_csv_safe(value) for value in entry])
    return stream.getvalue().encode('utf-8-sig')


def _xlsx_bytes(report):
    # Lazy import: monitoring and text reports still work without openpyxl.
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    book = Workbook()
    book.remove(book.active)
    for section, headers, rows in _tables(report):
        sheet = book.create_sheet(section)
        sheet.append(headers)
        for row_index, row in enumerate(rows, 2):
            for col, value in enumerate(row, 1):
                cell = sheet.cell(row_index, col, value)
                if isinstance(value, str):
                    cell.data_type = 's'  # never interpret untrusted text as a formula
                elif isinstance(value, float):
                    cell.number_format = '0.0000'
        sheet.freeze_panes = 'B2' if section in ('Statistics', 'Trends') else 'A2'
        if section != 'Notes':
            sheet.auto_filter.ref = sheet.dimensions
        sheet.sheet_view.showGridLines = False
        for cell in sheet[1]:
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='203B5C')
            cell.alignment = Alignment(vertical='center', wrap_text=True)
        sheet.row_dimensions[1].height = 30
        for col, cells in enumerate(sheet.columns, 1):
            width = max(len(str(cell.value or '')) for cell in cells)
            sheet.column_dimensions[get_column_letter(col)].width = min(100 if section == 'Notes' else 42, max(12, width+3))
        if section == 'Notes':
            for cells in sheet.iter_rows(min_row=2):
                cells[0].alignment = Alignment(wrap_text=True, vertical='center')
                sheet.row_dimensions[cells[0].row].height = 30
        else:
            for cells in sheet.iter_rows(min_row=2):
                if cells[0].row % 2 == 0:
                    for cell in cells:
                        cell.fill = PatternFill('solid', fgColor='EAF1F8')
    stream = io.BytesIO()
    book.save(stream)
    book.close()
    return stream.getvalue()


class ReportExporter:
    @staticmethod
    def export(report, output):
        """Write a new CSV/XLSX only. Never overwrite or leave an ordinary partial write."""
        path = Path(output)
        extension = path.suffix.lower()
        if extension not in ('.csv', '.xlsx'):
            raise ValueError('Output must be .csv or .xlsx')
        if path.exists():
            raise FileExistsError(path)
        payload = _csv_bytes(report) if extension == '.csv' else _xlsx_bytes(report)
        # Exclusive creation also protects against a competing writer after the existence check.
        handle = path.open('xb')
        try:
            with handle:
                if handle.write(payload) != len(payload):
                    raise OSError('Incomplete report write')
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return path
