"""Process table using Qt Model/View instead of per-cell widgets."""
from PySide6.QtCore import Qt, QItemSelectionModel
from PySide6.QtWidgets import QTableView, QHeaderView, QAbstractItemView
from ui.models.process_table_model import ProcessTableModel, ProcessFilterModel


class ProcessTable(QTableView):
    HEADERS = list(ProcessTableModel.HEADERS)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.processes = []
        self.search_query = ''
        self.source_model = ProcessTableModel(self)
        self.proxy_model = ProcessFilterModel(self)
        self.proxy_model.setSourceModel(self.source_model)
        self.setModel(self.proxy_model)
        self.setup_table()

    def setup_table(self):
        self.setObjectName('processTable')
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(34)
        self.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for column, width in ((0, 70), (2, 90), (3, 100), (4, 110), (5, 100), (6, 80)):
            self.setColumnWidth(column, width)
        self.setMinimumHeight(350)
        self.setSortingEnabled(True)
        self.sort_by_cpu()

    def rowCount(self):
        return self.proxy_model.rowCount()

    def set_processes(self, processes):
        self.processes = list(processes)
        self.refresh_table()

    def _selected_identity(self):
        index = self.currentIndex()
        if index.isValid() and self.selectionModel().isSelected(index):
            source = self.proxy_model.mapToSource(index)
            return self.source_model.data(source, ProcessTableModel.ID_ROLE)
        return None

    def _restore_selection(self, identity):
        if identity is None:
            return
        for row, (_, _, key) in enumerate(self.source_model.rows):
            if key == identity:
                index = self.proxy_model.mapFromSource(self.source_model.index(row, 0))
                if index.isValid():
                    self.selectionModel().setCurrentIndex(index, QItemSelectionModel.SelectionFlag.ClearAndSelect | QItemSelectionModel.SelectionFlag.Rows)
                break

    def refresh_table(self):
        """Keep benchmark instrumentation compatible with the existing API."""
        identity = self._selected_identity()
        self.setUpdatesEnabled(False)
        try:
            self.source_model.replace_processes(self.processes)
            self._restore_selection(identity)
        finally:
            self.setUpdatesEnabled(True)

    def set_search_query(self, query):
        self.search_query = query.strip().lower()
        identity = self._selected_identity()
        self.proxy_model.set_query(self.search_query)
        self._restore_selection(identity)

    def get_filtered_processes(self):
        return [self.processes[self.proxy_model.mapToSource(self.proxy_model.index(row, 0)).row()] for row in range(self.rowCount())]

    def sort_by_cpu(self):
        self.sortByColumn(2, Qt.SortOrder.DescendingOrder)

    def sort_by_memory(self):
        self.sortByColumn(4, Qt.SortOrder.DescendingOrder)
