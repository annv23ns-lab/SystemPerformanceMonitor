"""Adapt fresh monitoring observations to AlertService and the async writer."""
from dataclasses import asdict
from datetime import datetime
from services.alert_service import AlertService
from services.alert_writer import AlertWriter


class AlertRuntime:
    """Single monitoring-thread owner; DB registration/writes occur elsewhere."""
    def __init__(self, system, *, writer=None, rules=None):
        self.writer = writer if writer is not None else AlertWriter(system)
        self.rules = rules
        self.engine = None
        self.skipped_snapshots = 0
        self.evaluation_errors = 0
        self.last_evaluation_error = None

    def start(self):
        self.writer.start()

    def observe(self, snapshot):
        system_id = self.writer.system_id
        if system_id is None:
            self.skipped_snapshots += 1
            return ()
        if self.engine is None:
            self.engine = AlertService(system_id, self.rules)
        source = snapshot['alert_source']
        memory = snapshot['memory']
        swap = memory['swap']
        parts = {}
        for partition in snapshot['disk']['partitions']:
            key = partition['mountpoint']
            # An ambiguous duplicate is invalid evidence, not another sample.
            parts[key] = None if key in parts else partition['usage_percent']
        frames = [('cpu', {'cpu': snapshot['cpu']['usage_percent']}, source['cpu']),
                  ('ram', {'ram': memory['ram']['usage_percent']}, source['memory']),
                  ('swap', {'swap': swap['usage_percent']} if swap['total'] > 0 else {}, source['memory']),
                  ('disk', parts, source['disk'])]
        events = []
        for metric, values, (utc, mono) in frames:
            if utc is None or mono is None:
                continue
            try:
                output = self.engine.evaluate(metric, values, observed_at=datetime.fromisoformat(utc), monotonic_time=mono)
                for event in output:
                    self.writer.submit(event)
                    events.append(event)
            except Exception as error:
                self.evaluation_errors += 1
                self.last_evaluation_error = f'{type(error).__name__}: {error}'
        return tuple(events)

    def active_alerts(self):
        return () if self.engine is None else self.engine.active_alerts()

    def get_statistics(self):
        return {**self.writer.get_statistics(), 'skipped_snapshots': self.skipped_snapshots,
                'evaluation_errors': self.evaluation_errors, 'last_evaluation_error': self.last_evaluation_error,
                'evaluation': None if self.engine is None else asdict(self.engine.counters),
                'active_alerts': len(self.active_alerts())}

    def request_stop(self):
        self.writer.request_stop()

    def stop(self, timeout=15):
        return self.writer.stop(timeout)
