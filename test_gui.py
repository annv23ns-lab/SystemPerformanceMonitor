import sys
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QLabel,
    QVBoxLayout
)
from PySide6.QtCore import Qt

app = QApplication(sys.argv)

window = QWidget()
window.setWindowTitle("System Performance Monitor")
window.resize(800, 500)

layout = QVBoxLayout()

title = QLabel("SYSTEM PERFORMANCE MONITOR")
title.setAlignment(Qt.AlignmentFlag.AlignCenter)
title.setStyleSheet("""
    font-size: 26px;
    font-weight: bold;
    color: #38BDF8;
""")

status = QLabel("PySide6 GUI is working successfully!")
status.setAlignment(Qt.AlignmentFlag.AlignCenter)
status.setStyleSheet("""
    font-size: 16px;
    color: #4ADE80;
""")

layout.addStretch()
layout.addWidget(title)
layout.addWidget(status)
layout.addStretch()

window.setLayout(layout)
window.setStyleSheet("background-color: #0F172A;")

window.show()

sys.exit(app.exec())
