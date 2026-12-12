"""Edit alert rules for the next application session; no DB access."""
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QSpinBox, QPushButton)
from config.alert_settings import METRICS, save_alert_settings, settings_path
from services.alert_service import AlertRule, default_rules


class SettingsPage(QWidget):
    def __init__(self, loaded, parent=None, *, path=None):
        super().__init__(parent)
        self._startup = dict(loaded.rules)
        self._path = path if path is not None else settings_path()
        self._saved = dict(loaded.rules)
        self._fields = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        intro = QLabel('Alert thresholds — changes apply after restarting the application.')
        intro.setWordWrap(True)
        layout.addWidget(intro)
        grid = QGridLayout()
        for col, header in enumerate(('Resource', 'Warning (%)', 'Critical (%)', 'Samples', 'Hysteresis (pp)')):
            grid.addWidget(QLabel(header), 0, col)
        for row, metric_name in enumerate(METRICS, 1):
            grid.addWidget(QLabel(metric_name.upper()), row, 0)
            warning_field, critical_field, hysteresis_field = (QLineEdit() for _ in range(3))
            samples_field = QSpinBox()
            samples_field.setRange(1, 100)
            self._fields[metric_name] = (warning_field, critical_field, samples_field, hysteresis_field)
            for col, field in enumerate(self._fields[metric_name], 1):
                grid.addWidget(field, row, col)
        layout.addLayout(grid)
        help_label = QLabel('0 < Warning < Critical ≤ 100; 0 < Hysteresis < Warning. '
                            'Recovery uses strict lower bounds. Use a decimal point for fractions. '
                            'CPU/RAM/Swap sample gap: 3 s; Disk: 30 s (unchanged).')
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        self.effective_label = QLabel('')
        self.effective_label.setWordWrap(True)
        layout.addWidget(self.effective_label)
        self.message_label = QLabel(loaded.warning)
        self.message_label.setWordWrap(True)
        layout.addWidget(self.message_label)
        self.path_label = QLabel(f'Local settings: {self._path}')
        self.path_label.setWordWrap(True)
        layout.addWidget(self.path_label)
        buttons = QHBoxLayout()
        self.reset_button = QPushButton('Restore defaults (draft)')
        self.revert_button = QPushButton('Discard edits')
        self.save_button = QPushButton('Save for next restart')
        for button in (self.reset_button, self.revert_button, self.save_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        layout.addStretch(1)
        self._populate(self._saved)
        self._update_effective()
        self.reset_button.clicked.connect(self._restore_defaults)
        self.revert_button.clicked.connect(self._discard)
        self.save_button.clicked.connect(self._save)

    def _populate(self, rules):
        for key, (w, c, n, h) in self._fields.items():
            rule = rules[key]
            w.setText(str(rule.warning))
            c.setText(str(rule.critical))
            n.setValue(rule.confirmation_samples)
            h.setText(str(rule.hysteresis))

    def _update_effective(self):
        summary = '; '.join(f'{m.upper()}: {r.warning:g}/{r.critical:g}%, {r.confirmation_samples} samples, hysteresis {r.hysteresis:g} pp' for m, r in self._startup.items())
        pending = ' Restart required for saved changes.' if self._saved != self._startup else ' No saved rule changes pending.'
        self.effective_label.setText('Active for this session: ' + summary + '.' + pending)

    def _restore_defaults(self):
        self._populate(default_rules())
        self.message_label.setText('Defaults loaded into draft. Save to persist them.')

    def _discard(self):
        self._populate(self._saved)
        self.message_label.setText('Unsaved edits discarded.')

    def _save(self):
        rules = {}
        try:
            for key, (w, c, n, h) in self._fields.items():
                try:
                    rules[key] = AlertRule(float(w.text()), float(c.text()), n.value(), float(h.text()), default_rules()[key].max_gap_seconds)
                except (ValueError, OverflowError) as error:
                    raise ValueError(f'{key.upper()}: invalid thresholds, sample count or hysteresis') from error
            save_alert_settings(rules, self._path)
        except (ValueError, OSError) as error:
            self.message_label.setText(f'Settings not saved: {error}')
            return
        self._saved = rules
        self._update_effective()
        self.message_label.setText('Settings saved. Restart to apply.' if rules != self._startup else 'Settings saved; active rules unchanged.')
