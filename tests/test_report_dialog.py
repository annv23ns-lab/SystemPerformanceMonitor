"""Qt report lifecycle tests, no MySQL access."""
from datetime import datetime, timedelta
from threading import Event
from unittest.mock import MagicMock
from pathlib import Path

import pytest
from services.report_service import PerformanceReport, AlertSummary
from ui.pages.report_dialog import ReportDialog

pytestmark = pytest.mark.gui
START = datetime(2026,12,11)
END = START+timedelta(minutes=10)


def report():
    return PerformanceReport(1,START,END,END,300,15,3,(),(),AlertSummary(0,False,(),(),0,0,0))


@pytest.fixture
def dialog(qtbot):
    generator=MagicMock(return_value=report())
    exporter=MagicMock(side_effect=lambda r,p:Path(p))
    d=ReportDialog(generator=generator,exporter=exporter)
    qtbot.addWidget(d)
    yield d,generator,exporter
    d.request_shutdown()
    assert d.worker.wait(3000)
    qtbot.waitUntil(lambda:not d.is_busy(),timeout=3000)
    d.close()


def test_generate_preview(dialog,qtbot):
    d,g,e=dialog
    assert not d.csv_button.isEnabled()
    assert d.open_report(1,START,END)
    qtbot.waitUntil(lambda:not d.is_busy(),timeout=3000)
    g.assert_called_once_with(1,START,END)
    assert 'SYSTEM PERFORMANCE REPORT' in d.preview.toPlainText()
    assert d.csv_button.isEnabled() and d.xlsx_button.isEnabled()


def test_export_reuses_preview(dialog,qtbot,tmp_path):
    d,g,e=dialog
    d.open_report(1,START,END)
    qtbot.waitUntil(lambda:not d.is_busy(),timeout=3000)
    path=tmp_path/'test.xlsx'
    assert d.export_to(path)
    qtbot.waitUntil(lambda:not d.is_busy(),timeout=3000)
    e.assert_called_once_with(g.return_value,path)
    g.assert_called_once()
    assert 'Exported:' in d.status_label.text()


def test_generation_failure_clears_old_report(dialog,qtbot):
    d,g,e=dialog
    d.open_report(1,START,END)
    qtbot.waitUntil(lambda:not d.is_busy(),timeout=3000)
    g.side_effect=RuntimeError('private details')
    d.open_report(1,START,END)
    qtbot.waitUntil(lambda:not d.is_busy(),timeout=3000)
    assert not d.csv_button.isEnabled()
    assert not d.preview.toPlainText()
    assert 'RuntimeError' in d.status_label.text() and 'private details' not in d.status_label.text()


def test_export_failure_keeps_preview(dialog,qtbot,tmp_path):
    d,g,e=dialog
    d.open_report(1,START,END)
    qtbot.waitUntil(lambda:not d.is_busy(),timeout=3000)
    e.side_effect=FileExistsError('private path')
    d.export_to(tmp_path/'r.csv')
    qtbot.waitUntil(lambda:not d.is_busy(),timeout=3000)
    assert d.csv_button.isEnabled()
    assert 'SYSTEM PERFORMANCE REPORT' in d.preview.toPlainText()
    assert 'FileExistsError' in d.status_label.text()


def test_shutdown_waits_for_query(dialog,qtbot):
    d,g,e=dialog
    entered,release=Event(),Event()
    def blocked(*args):
        entered.set()
        release.wait(3)
        return report()
    g.side_effect=blocked
    try:
        d.open_report(1,START,END)
        qtbot.waitUntil(entered.is_set,timeout=2000)
        assert not d.open_report(1,START,END)
        d.request_shutdown()
        assert d.is_busy()
        assert not d.close()
    finally:
        release.set()
    qtbot.waitUntil(lambda:not d.is_busy(),timeout=3000)
    assert not d.isVisible()
    assert not d.csv_button.isEnabled()
