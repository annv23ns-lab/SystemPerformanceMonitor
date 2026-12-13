"""On-demand historical analytics; query and calculations run in a QThread."""
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QThread, Signal, Slot
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QFileDialog,
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.backends.backend_qt import NavigationToolbar2QT
from services.academic_analytics import AcademicAnalyticsService, METRICS
from services.academic_visualization import AcademicVisualizationService, LABELS


CHART_CHOICES = (
    ('Resource trends', 'resource_trends'), ('Network trends', 'network_trends'),
    ('Resource means', 'resource_means'), ('Histogram', 'histogram'),
    ('Box plot', 'boxplot'), ('Pearson correlation', 'correlation'),
)


def analyze_history(system_id, start, end, *, bucket_seconds):
    from database.historical_repository import HistoricalRepository
    return AcademicAnalyticsService(HistoricalRepository()).analyze(
        system_id, start, end, bucket_seconds=bucket_seconds)


class AnalyticsCanvas(FigureCanvasQTAgg):
    """Ignore deferred draws after this canvas has been replaced by another chart."""
    def __init__(self, figure):
        self.retired = False
        super().__init__(figure)

    def retire(self):
        self.retired = True
        # Disable layout on discarded figures even if a backend draw is pending.
        self.figure.set_layout_engine('none')

    def draw(self):
        if not self.retired:
            super().draw()

    def draw_idle(self):
        if not self.retired:
            super().draw_idle()


class AnalyticsToolbar(NavigationToolbar2QT):
    # Keep PNG export on the explicitly non-overwriting application action.
    toolitems = tuple(item for item in NavigationToolbar2QT.toolitems
                      if item[0] not in ('Save', 'Subplots', 'Customize'))


class AnalyticsWorker(QThread):
    result_ready = Signal(object)
    failed = Signal(str)

    def __init__(self, generator, parent=None):
        super().__init__(parent)
        self.generator = generator
        self.task = None

    def run(self):
        try:
            system_id, start, end, bucket = self.task
            result = self.generator(system_id, start, end, bucket_seconds=bucket)
            self.result_ready.emit(result)
        except ValueError as exc:
            # Input validation errors from the analysis service contain no credentials.
            self.failed.emit(f'Analysis failed: {exc}')
        except Exception:
            self.failed.emit('Analysis failed. Check MySQL and the selected time range.')
        finally:
            self.task = None


class AcademicAnalyticsDialog(QDialog):
    def __init__(self, parent=None, generator=analyze_history):
        super().__init__(parent)
        self.setWindowTitle('Analytics Dashboard | NumPy, Pandas & Matplotlib')
        self.resize(1050, 760)
        self._analysis = None
        self._figure = None
        self._canvas = None
        self._toolbar = None
        self._busy = False
        self._closing = False
        self._selection = None
        self.worker = AnalyticsWorker(generator, self)
        self.worker.result_ready.connect(self._result)
        self.worker.failed.connect(self._failed)
        self.worker.finished.connect(self._finished)

        layout = QVBoxLayout(self)
        self.range_label = QLabel('Select a system and time range in History.')
        self.range_label.setWordWrap(True)
        layout.addWidget(self.range_label)
        row = QHBoxLayout()
        row.addWidget(QLabel('Bucket'))
        self.bucket_selector = QComboBox()
        for label, seconds in [('1 minute', 60), ('5 minutes', 300), ('15 minutes', 900), ('1 hour', 3600)]:
            self.bucket_selector.addItem(label, seconds)
        self.bucket_selector.setCurrentIndex(1)
        row.addWidget(self.bucket_selector)
        self.analyze_button = QPushButton('Analyze data')
        self.analyze_button.clicked.connect(self.run_analysis)
        row.addWidget(self.analyze_button)
        row.addStretch()
        layout.addLayout(row)
        self.status_label = QLabel('Ready')
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.summary_label = QLabel('No analysis loaded')
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(['Metric', 'Valid', 'Missing/invalid', 'Min', 'Max', 'Mean', 'Median', 'P95'])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(175)
        self.table.setMaximumHeight(215)
        layout.addWidget(self.table)
        charts = QHBoxLayout()
        charts.addWidget(QLabel('Chart'))
        self.chart_selector = QComboBox()
        for label, value in CHART_CHOICES:
            self.chart_selector.addItem(label, value)
        charts.addWidget(self.chart_selector, 1)
        self.metric_selector = QComboBox()
        for metric in ('cpu', 'ram', 'swap', 'disk'):
            self.metric_selector.addItem(LABELS[metric], metric)
        charts.addWidget(self.metric_selector)
        self.export_button = QPushButton('Export PNG')
        self.export_button.clicked.connect(self.choose_export)
        charts.addWidget(self.export_button)
        self.close_button = QPushButton('Close')
        self.close_button.clicked.connect(self.close)
        charts.addWidget(self.close_button)
        layout.addLayout(charts)
        self.figure_layout = QVBoxLayout()
        layout.addLayout(self.figure_layout, 1)
        self.chart_selector.currentIndexChanged.connect(self.render_chart)
        self.metric_selector.currentIndexChanged.connect(self.render_chart)
        self._controls()

    def is_busy(self):
        return self._busy or self.worker.isRunning()

    def _controls(self):
        idle = not self._closing and not self.is_busy()
        self.analyze_button.setEnabled(idle and self._selection is not None)
        self.bucket_selector.setEnabled(idle)
        self.chart_selector.setEnabled(idle and self._analysis is not None)
        self.metric_selector.setEnabled(idle and self._analysis is not None and self.chart_selector.currentData() == 'histogram')
        self.export_button.setEnabled(idle and self._figure is not None)
        self.close_button.setEnabled(not self.is_busy())

    def _clear_figure(self):
        if self._canvas is not None:
            self._canvas.retire()
        for widget in (self._toolbar, self._canvas):
            if widget is not None:
                self.figure_layout.removeWidget(widget)
                widget.hide()
                widget.deleteLater()
        self._toolbar = self._canvas = self._figure = None

    def _clear_result(self):
        self._analysis = None
        self._clear_figure()
        self.table.setRowCount(0)
        self.summary_label.setText('No analysis loaded')

    def open_analysis(self, system_id, start, end):
        if self.is_busy() or self._closing:
            return False
        self._selection = (system_id, start, end)
        self.range_label.setText(f'System {system_id} | {start:%Y-%m-%d %H:%M:%S} to {end:%Y-%m-%d %H:%M:%S} UTC')
        self.show()
        self.raise_()
        self.activateWindow()
        return self.run_analysis()

    @Slot()
    def run_analysis(self):
        if self.is_busy() or self._closing or self._selection is None:
            return False
        self._clear_result()
        self._busy = True
        self.status_label.setText('Querying MySQL and analyzing data in background...')
        self.worker.task = (*self._selection, self.bucket_selector.currentData())
        self._controls()
        self.worker.start()
        return True

    @Slot(object)
    def _result(self, analysis):
        if self._closing:
            return
        self._analysis = analysis
        self.table.setRowCount(len(METRICS))
        for row, name in enumerate(METRICS):
            stats = analysis.statistics[name]
            def fmt(value):
                return 'N/A' if value is None else f'{value:.4f}'
            values = (f'{LABELS[name]} ({stats.unit})', str(stats.sample_count), str(stats.invalid_samples),
                      *(fmt(getattr(stats, field)) for field in ('minimum', 'maximum', 'mean', 'median', 'p95')))
            for col, value in enumerate(values):
                self.table.setItem(row, col, QTableWidgetItem(value))
        nonempty = int((analysis.bucket_counts.sum(axis=1) > 0).sum())
        self.summary_label.setText(f'Snapshots: {len(analysis.samples)} | Source rows: {sum(analysis.record_counts.values())} | '
                                   f'Buckets with valid data: {nonempty}/{len(analysis.bucket_means)} | Bucket: {analysis.bucket_seconds}s')
        self.status_label.setText('Analysis complete.' if len(analysis.samples) else 'No data in selected range.')
        self.render_chart()

    @Slot()
    def render_chart(self):
        if self._analysis is None or self._closing:
            return
        self._clear_figure()
        try:
            figure = AcademicVisualizationService.create_figure(
                self._analysis, self.chart_selector.currentData(), metric=self.metric_selector.currentData())
            canvas = AnalyticsCanvas(figure)
            canvas.setMinimumSize(600, 300)
            toolbar = AnalyticsToolbar(canvas, self)
            self._figure, self._canvas, self._toolbar = figure, canvas, toolbar
            self.figure_layout.addWidget(toolbar)
            self.figure_layout.addWidget(canvas, 1)
            # Let Qt assign the new canvas geometry before constrained layout.
            self.figure_layout.activate()
            canvas.draw_idle()
        except Exception:
            self._clear_figure()
            self.status_label.setText('Chart rendering failed. Select another chart or rerun analysis.')
        self._controls()

    @Slot()
    def choose_export(self):
        if self._figure is None or self.is_busy() or self._closing:
            return
        directory = Path.home() / 'SPM_Reports'
        if not directory.is_dir():
            directory = Path.home()
        default = directory / f'analytics_{self.chart_selector.currentData()}_{datetime.now():%Y%m%d_%H%M%S_%f}.png'
        path, _ = QFileDialog.getSaveFileName(self, 'Export new PNG (no overwrite)', str(default), 'PNG (*.png)')
        if path:
            if not Path(path).suffix:
                path += '.png'
            self.export_to(path)

    def export_to(self, path):
        if self._figure is None or self.is_busy() or self._closing:
            return False
        try:
            AcademicVisualizationService.save_png(self._figure, path)
        except FileExistsError:
            self.status_label.setText('File already exists. Choose a new filename.')
            return False
        except Exception:
            self.status_label.setText('PNG export failed. Check the destination and filename.')
            return False
        self.status_label.setText(f'Exported: {path}')
        return True

    @Slot(str)
    def _failed(self, message):
        if not self._closing:
            self.status_label.setText(message)

    @Slot()
    def _finished(self):
        self._busy = False
        self._controls()
        if self._closing:
            self.close()

    def request_shutdown(self):
        self._closing = True
        self._controls()
        if not self.is_busy():
            self.close()
        else:
            self.status_label.setText('Waiting for analysis to finish...')

    def reject(self):
        if not self.is_busy():
            super().reject()

    def closeEvent(self, event):
        if self.is_busy():
            event.ignore()
            self.status_label.setText('Please wait for the analysis to finish.')
        else:
            event.accept()
