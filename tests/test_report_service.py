from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest

from services.report_service import ReportService

START = datetime(2026, 12, 11)
END = START + timedelta(minutes=10)


def event(kind='activation', severity='warning', ack=None, episode='a'):
    return dict(event_type=kind, severity=severity, acknowledged_at=ack, episode_id=episode)


@pytest.fixture
def repos():
    h, a = MagicMock(), MagicMock()
    h.get_systems.return_value = [{'system_id': 1, 'hostname': 'private-host'}]
    timestamps = [START, START + timedelta(seconds=5), START + timedelta(seconds=10)]
    h.get_cpu_history.return_value = [dict(collected_at=t, usage_percent=v) for t,v in zip(timestamps,[85,90,95])]
    h.get_memory_history.return_value = [dict(collected_at=t, ram_usage_percent=40, swap_total=0, swap_usage_percent=0) for t in timestamps]
    h.get_disk_history.return_value = [dict(snapshot_id=i, collected_at=t, mountpoint=m, total_bytes=total, used_bytes=used, usage_percent=used/total*100) for i,t in enumerate(timestamps,1) for m,total,used in [('C:',100,90),('D:',900,90)]]
    h.get_network_history.return_value = [dict(collected_at=t, upload_speed=0, download_speed=100) for t in timestamps]
    a.get_events.return_value = [event(ack=START),event('recovery','normal')]
    return h,a


def test_report_values(repos):
    r = ReportService(*repos).generate(1,START,END)
    m = {x.name:x for x in r.metrics}
    assert dict(r.record_counts) == dict(cpu=3,memory=3,disk=6,network=3)
    assert m['cpu'].statistics.mean == 90
    assert m['cpu'].statistics.p95 == 95
    assert m['cpu'].high_load_runs == 1
    assert m['cpu'].bucket_count == 2 and m['cpu'].empty_buckets == 1
    assert m['disk.aggregate'].statistics.mean == pytest.approx(18)
    assert m['memory.swap'].statistics.sample_count == 0
    assert m['memory.swap'].statistics.invalid_samples == 3
    assert m['network.upload_speed'].statistics.mean == 0
    assert r.alerts.event_count == 2 and r.alerts.acknowledged == r.alerts.acknowledgeable == 1
    assert r.alerts.distinct_episodes == 1
    assert dict(r.alerts.by_type)['recovery'] == 1
    assert not r.alerts.truncated
    for name in ReportService.DATASETS:
        getattr(repos[0],f'get_{name}_history').assert_called_once_with(1,START,END)
    repos[1].get_events.assert_called_once_with(1,START,END,limit=1000)


def test_report_text(repos):
    text = ReportService.render_text(ReportService(*repos).generate(1,START,END))
    for token in ['UTC','N/A','nearest rank','not uptime','COMMITTED ALERT SUMMARY','test events','No database writes requested']:
        assert token in text
    assert 'private-host' not in text


def test_empty(repos):
    for name in ReportService.DATASETS:
        getattr(repos[0],f'get_{name}_history').return_value = []
    repos[1].get_events.return_value=[]
    r=ReportService(*repos).generate(1,START,END)
    assert all(m.statistics.sample_count==0 and m.statistics.mean is None and m.empty_buckets==2 for m in r.metrics)
    assert r.alerts.event_count==0


def test_alert_truncation(repos):
    repos[1].get_events.return_value=[event() for _ in range(1000)]
    r=ReportService(*repos).generate(1,START,END)
    assert r.alerts.truncated and r.alerts.event_count==999
    assert 'TRUNCATED' in ReportService.render_text(r)


@pytest.mark.parametrize('system_id,start,end',[(True,START,END),(0,START,END),(-1,START,END),(2**64,START,END),(1,END,START),(1,START,START),(1,START,START+timedelta(days=8)),(1,'bad',END)])
def test_invalid_request(repos,system_id,start,end):
    with pytest.raises(ValueError):
        ReportService(*repos).generate(system_id,start,end)
    repos[0].get_systems.assert_not_called()


def test_missing_system(repos):
    with pytest.raises(ValueError,match='not found'):
        ReportService(*repos).generate(2,START,END)
    repos[0].get_cpu_history.assert_not_called()


def test_range_normalization(repos):
    tz=timezone(timedelta(hours=7))
    r=ReportService(*repos).generate(1,(START+timedelta(hours=7)).replace(tzinfo=tz),END.replace(tzinfo=timezone.utc))
    assert (r.start,r.end)==(START,END)


def test_record_limit(repos,monkeypatch):
    monkeypatch.setattr(ReportService,'MAX_RECORDS',2)
    with pytest.raises(ValueError,match='record limit'):
        ReportService(*repos).generate(1,START,END)
    repos[0].get_memory_history.assert_not_called()
    repos[1].get_events.assert_not_called()


def test_series_limit(repos,monkeypatch):
    monkeypatch.setattr(ReportService,'MAX_SERIES',7)
    with pytest.raises(ValueError,match='metric series'):
        ReportService(*repos).generate(1,START,END)


@pytest.mark.parametrize('which',['history','alerts'])
def test_query_failure_propagates(repos,which):
    target=repos[0].get_memory_history if which=='history' else repos[1].get_events
    target.side_effect=RuntimeError('offline')
    with pytest.raises(RuntimeError,match='offline'):
        ReportService(*repos).generate(1,START,END)


def test_missing_partition_trend_counts(repos):
    repos[0].get_disk_history.return_value.pop()
    r=ReportService(*repos).generate(1,START,END)
    m=next(m for m in r.metrics if m.name=='disk.partitions.D:')
    assert m.statistics.sample_count==2 and m.statistics.invalid_samples==0
    assert m.trend_invalid_samples==1


def test_invalid_bucket_before_io(repos):
    with pytest.raises(ValueError):
        ReportService(*repos).generate(1,START,END,bucket_seconds=0)
    repos[0].get_systems.assert_not_called()


def test_exact_alert_limit_not_truncated(repos):
    repos[1].get_events.return_value=[event() for _ in range(999)]
    r=ReportService(*repos).generate(1,START,END)
    assert not r.alerts.truncated and r.alerts.event_count==999


@pytest.fixture
def cli(repos,monkeypatch):
    import sys
    from types import ModuleType
    import generate_report
    for name,cls,repo in [('historical_repository','HistoricalRepository',repos[0]),('alert_repository','AlertRepository',repos[1])]:
        module=ModuleType('database.'+name)
        setattr(module,cls,lambda repo=repo:repo)
        monkeypatch.setitem(sys.modules,module.__name__,module)
    def run(*args):
        monkeypatch.setattr(sys,'argv',['generate_report.py','--start',START.isoformat(),'--end',END.isoformat(),*args])
        return generate_report.main()
    return run


def test_cli_preview(cli,capsys):
    assert cli()==0
    assert 'SYSTEM PERFORMANCE REPORT' in capsys.readouterr().out


def test_cli_file_no_overwrite(cli,tmp_path):
    path=tmp_path/'report.txt'
    assert cli('--output',str(path))==0
    content=path.read_text(encoding='utf-8')
    assert 'COMMITTED ALERT SUMMARY' in content
    assert cli('--output',str(path))==1
    assert path.read_text(encoding='utf-8')==content


def test_cli_failure_no_file(cli,repos,tmp_path,capsys):
    repos[1].get_events.side_effect=RuntimeError('private error details')
    path=tmp_path/'report.txt'
    assert cli('--output',str(path))==1
    assert not path.exists()
    assert 'private error details' not in capsys.readouterr().out


def test_cli_wrong_extension(cli,tmp_path):
    with pytest.raises(SystemExit) as exc:
        cli('--output',str(tmp_path/'report.csv'))
    assert exc.value.code==2
