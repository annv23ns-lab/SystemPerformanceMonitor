
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QVBoxLayout,
    QProgressBar,
)


class MetricCard(QFrame):
    """Reusable card for displaying system metrics."""

    def __init__(
        self,
        title,
        value="--",
        subtitle="",
        accent_color="#60A5FA",
        show_progress=True,
        parent=None
    ):
        super().__init__(parent)

        self.setObjectName("metricCard")
        self.accent_color = accent_color

        self.setMinimumHeight(145)

        self.setup_ui(
            title,
            value,
            subtitle,
            show_progress
        )

    def setup_ui(
        self,
        title,
        value,
        subtitle,
        show_progress
    ):

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            18, 16, 18, 16
        )

        layout.setSpacing(10)

        self.title_label = QLabel(title)

        self.title_label.setObjectName(
            "metricTitle"
        )

        self.value_label = QLabel(str(value))

        self.value_label.setObjectName(
            "metricValue"
        )

        self.value_label.setStyleSheet(
            f"color: {self.accent_color};"
        )

        self.subtitle_label = QLabel(subtitle)

        self.subtitle_label.setObjectName(
            "metricSubtitle"
        )

        self.progress_bar = QProgressBar()

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)

        self.progress_bar.setStyleSheet(
            f"""
            QProgressBar::chunk {{
                background-color: {self.accent_color};
                border-radius: 4px;
            }}
            """
        )

        self.progress_bar.setVisible(
            show_progress
        )

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.subtitle_label)

        layout.addStretch()

    def set_value(self, value):

        self.value_label.setText(str(value))

    def set_subtitle(self, subtitle):

        self.subtitle_label.setText(
            str(subtitle)
        )

    def set_progress(self, value):

        value = max(0, min(100, float(value)))

        self.progress_bar.setValue(
            round(value)
        )

    def update_metric(
        self,
        value,
        subtitle=None,
        progress=None
    ):

        self.set_value(value)

        if subtitle is not None:
            self.set_subtitle(subtitle)

        if progress is not None:
            self.set_progress(progress)
