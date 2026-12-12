
import pytest

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QPushButton,
)


@pytest.mark.gui
def test_qapplication(qapp):
    """Verify that Qt application is available."""

    assert isinstance(qapp, QApplication)


@pytest.mark.gui
def test_widget_creation(qtbot):
    """Verify that a Qt widget can be created."""

    label = QLabel("System Performance Monitor")

    qtbot.addWidget(label)

    assert label.text() == "System Performance Monitor"


@pytest.mark.gui
def test_widget_visibility(qtbot):
    """Verify widget visibility."""

    label = QLabel("GUI Testing")

    qtbot.addWidget(label)

    label.show()

    assert label.isVisible()

    label.hide()

    assert not label.isVisible()


@pytest.mark.gui
def test_button_click(qtbot):
    """Verify mouse interaction and Qt signals."""

    button = QPushButton("Test Button")

    qtbot.addWidget(button)

    button.show()

    with qtbot.waitSignal(
        button.clicked,
        timeout=1000
    ):
        qtbot.mouseClick(
            button,
            Qt.MouseButton.LeftButton
        )
