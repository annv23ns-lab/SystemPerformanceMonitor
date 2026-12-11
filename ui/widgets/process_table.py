
from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
)


class NumericTableItem(QTableWidgetItem):
    """Table item supporting numeric sorting."""

    def __init__(self, value, text=None):

        super().__init__(
            str(value) if text is None else text
        )

        self.setData(
            Qt.ItemDataRole.UserRole,
            value
        )

        self.setTextAlignment(
            Qt.AlignmentFlag.AlignRight |
            Qt.AlignmentFlag.AlignVCenter
        )

    def __lt__(self, other):

        left = self.data(
            Qt.ItemDataRole.UserRole
        )

        right = other.data(
            Qt.ItemDataRole.UserRole
        )

        if left is not None and right is not None:
            return left < right

        return super().__lt__(other)


class ProcessTable(QTableWidget):
    """Reusable process monitoring table."""

    HEADERS = [
        "PID",
        "Process Name",
        "CPU (%)",
        "Memory (%)",
        "RSS (MiB)",
        "Status",
        "Threads",
    ]

    def __init__(self, parent=None):

        super().__init__(parent)

        self.processes = []
        self.search_query = ""

        self.setup_table()

    def setup_table(self):

        self.setObjectName("processTable")

        self.setColumnCount(
            len(self.HEADERS)
        )

        self.setHorizontalHeaderLabels(
            self.HEADERS
        )

        self.setAlternatingRowColors(True)

        self.setShowGrid(False)

        self.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.verticalHeader().setVisible(False)

        self.verticalHeader().setDefaultSectionSize(34)

        header = self.horizontalHeader()

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )

        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )

        self.setColumnWidth(0, 70)
        self.setColumnWidth(2, 90)
        self.setColumnWidth(3, 100)
        self.setColumnWidth(4, 110)
        self.setColumnWidth(5, 100)
        self.setColumnWidth(6, 80)

        self.setMinimumHeight(350)

        self.setSortingEnabled(True)

        self.sortItems(
            2, Qt.SortOrder.DescendingOrder
        )

    def set_processes(self, processes):

        self.processes = list(processes)

        self.refresh_table()

    def set_search_query(self, query):

        self.search_query = query.strip().lower()

        self.refresh_table()

    def get_filtered_processes(self):

        if not self.search_query:
            return self.processes

        return [
            process
            for process in self.processes

            if (
                self.search_query
                in str(process["name"]).lower()

                or self.search_query
                in str(process["pid"])
            )
        ]

    def refresh_table(self):

        filtered = self.get_filtered_processes()

        header = self.horizontalHeader()

        sort_column = header.sortIndicatorSection()
        sort_order = header.sortIndicatorOrder()

        # Preserve the selected process

        selected_pid = None

        current_row = self.currentRow()

        if current_row >= 0:

            item = self.item(current_row, 0)

            if item is not None:

                selected_pid = item.data(
                    Qt.ItemDataRole.UserRole
                )

        # Disable sorting during table updates

        self.setSortingEnabled(False)
        self.setUpdatesEnabled(False)

        try:

            self.clearContents()
            self.setRowCount(len(filtered))

            for row, process in enumerate(filtered):

                pid = int(process["pid"])

                cpu = float(
                    process.get("cpu_percent", 0)
                )

                memory = float(
                    process.get("memory_percent", 0)
                )

                rss_mib = (
                    process.get("memory_rss", 0)
                    / (1024 ** 2)
                )

                threads = int(
                    process.get("threads", 0)
                )

                items = [
                    NumericTableItem(pid),

                    QTableWidgetItem(
                        str(process["name"])
                    ),

                    NumericTableItem(
                        cpu, f"{cpu:.1f}"
                    ),

                    NumericTableItem(
                        memory, f"{memory:.2f}"
                    ),

                    NumericTableItem(
                        rss_mib, f"{rss_mib:.2f}"
                    ),

                    QTableWidgetItem(
                        str(process.get("status", "N/A"))
                    ),

                    NumericTableItem(threads),
                ]

                for column, item in enumerate(items):

                    self.setItem(
                        row, column, item
                    )

        finally:

            self.setSortingEnabled(True)

            if sort_column >= 0:

                self.sortItems(
                    sort_column, sort_order
                )

            self.setUpdatesEnabled(True)

        # Restore the selected process

        if selected_pid is not None:

            for row in range(self.rowCount()):

                item = self.item(row, 0)

                if item.data(
                    Qt.ItemDataRole.UserRole
                ) == selected_pid:

                    self.selectRow(row)
                    break

    def sort_by_cpu(self):

        self.sortItems(
            2, Qt.SortOrder.DescendingOrder
        )

    def sort_by_memory(self):

        self.sortItems(
            4, Qt.SortOrder.DescendingOrder
        )
