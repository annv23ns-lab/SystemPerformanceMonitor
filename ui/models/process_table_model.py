"""Data model and search proxy for the process dashboard."""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt


class ProcessTableModel(QAbstractTableModel):
    HEADERS = ("PID", "Process Name", "CPU (%)", "Memory (%)", "RSS (MiB)", "Status", "Threads")
    SORT_ROLE = int(Qt.ItemDataRole.UserRole) + 1
    ID_ROLE = int(Qt.ItemDataRole.UserRole) + 2
    NUMERIC_COLUMNS = (0, 2, 3, 4, 6)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []

    def replace_processes(self, processes):
        # Convert once per snapshot, not for every paint or comparison.
        rows = []
        for p in processes:
            pid = int(p['pid'])
            name = str(p['name'])
            cpu = float(p.get('cpu_percent', 0))
            memory = float(p.get('memory_percent', 0))
            rss = float(p.get('memory_rss', 0)) / (1024 ** 2)
            status = str(p.get('status', 'N/A'))
            threads = int(p.get('threads', 0))
            raw = (pid, name, cpu, memory, rss, status, threads)
            display = (str(pid), name, f'{cpu:.1f}', f'{memory:.2f}', f'{rss:.2f}', status, str(threads))
            rows.append((raw, display, (pid, p.get('create_time'))))
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.HEADERS)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self.rows) or not 0 <= index.column() < len(self.HEADERS):
            return None
        raw, display, identity = self.rows[index.row()]
        col = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            return display[col]
        if role == self.SORT_ROLE:
            return raw[col]
        if role == self.ID_ROLE:
            return identity
        if role == Qt.ItemDataRole.TextAlignmentRole and col in self.NUMERIC_COLUMNS:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal and 0 <= section < len(self.HEADERS):
            return self.HEADERS[section]
        return super().headerData(section, orientation, role)


class ProcessFilterModel(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.query = ''
        self.setSortRole(ProcessTableModel.SORT_ROLE)
        self.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.setDynamicSortFilter(True)

    def set_query(self, query):
        query = query.strip().lower()
        if query != self.query:
            self.beginFilterChange()
            self.query = query
            self.endFilterChange(QSortFilterProxyModel.Direction.Rows)

    def filterAcceptsRow(self, source_row, source_parent):
        if not self.query:
            return True
        model = self.sourceModel()
        pid = model.data(model.index(source_row, 0, source_parent))
        name = model.data(model.index(source_row, 1, source_parent))
        return self.query in str(pid) or self.query in str(name).lower()
