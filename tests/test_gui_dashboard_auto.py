from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock
import math
import pytest
from ui.pages.cpu_page import CPUPage
from ui.pages.memory_page import MemoryPage
from ui.pages.disk_page import DiskPage
from ui.pages.network_page import NetworkPage
from ui.pages.process_page import ProcessPage
from ui.pages.history_page import HistoryPage
from ui.controllers.history_controller import HistoryController

pytestmark=pytest.mark.gui

@pytest.fixture
def snapshot():
    g=1024**3; m=1024**2
    p=dict(pid=10,name='python.exe',cpu_percent=20,memory_percent=1,memory_rss=m,threads=2,create_time=1)
    p2=dict(p,pid=20,name='Code.exe',cpu_percent=5,memory_rss=2*m)
    return dict(system=dict(processor='Test CPU',architecture='AMD64'),cpu=dict(usage_percent=25,physical_cores=2,logical_cores=4,per_core_usage=[10,20,30,40],frequency=dict(current=2500,min=1000,max=3000)),memory=dict(ram=dict(total=16*g,used=8*g,available=8*g,free=8*g,usage_percent=50),swap=dict(total=2*g,used=g,free=g,usage_percent=50)),disk=dict(partitions=[dict(device='C:',mountpoint='C:',filesystem='NTFS',total=100*g,used=40*g,free=60*g,usage_percent=40)],io=dict(read_speed=m,write_speed=2*m)),network=dict(interfaces=[],io=dict(download_speed=2*m,upload_speed=m,total_received=g,total_sent=g)),process=dict(total_processes=2,collected_processes=2,processes=[p,p2],top_cpu=[p],top_memory=[p2]),process_metadata=dict(is_ready=True,updated_at='2026-12-11T12:00:00+00:00',error=None,collection_time_ms=15))

def page(qtbot,cls):
    obj=cls(); qtbot.addWidget(obj); return obj

def test_cpu_dashboard(qtbot,snapshot):
    p=page(qtbot,CPUPage); p.update_snapshot(snapshot)
    assert p.usage_card.value_label.text()=='25.0%'
    assert len(p.core_charts)==4
    assert p.core_charts[-1].values[-1]==40

def test_cpu_core_change(qtbot,snapshot):
    p=page(qtbot,CPUPage); p.update_snapshot(snapshot)
    snapshot['cpu']['per_core_usage']=[30,40]; p.update_snapshot(snapshot)
    assert len(p.core_charts)==2

def test_memory_dashboard(qtbot,snapshot):
    p=page(qtbot,MemoryPage); p.update_snapshot(snapshot)
    assert p.ram_card.value_label.text()=='50.0%'
    assert p.total_card.value_label.text()=='16.00 GiB'
    assert p.chart.series['RAM'][-1]==50

def test_memory_without_swap(qtbot,snapshot):
    p=page(qtbot,MemoryPage); snapshot['memory']['swap']=dict(total=0,used=0,free=0,usage_percent=0); p.update_snapshot(snapshot)
    assert p.swap_card.value_label.text()=='N/A'
    assert math.isnan(p.chart.series['Swap'][-1])

def test_disk_dashboard(qtbot,snapshot):
    p=page(qtbot,DiskPage); p.update_snapshot(snapshot)
    assert p.usage_card.value_label.text()=='40.0%'
    assert p.chart.series['Read'][-1]==1 and p.chart.series['Write'][-1]==2

def test_disk_empty(qtbot,snapshot):
    p=page(qtbot,DiskPage); snapshot['disk']['partitions']=[]; p.update_snapshot(snapshot)
    assert p.usage_card.value_label.text()=='N/A'

def test_network_dashboard(qtbot,snapshot):
    p=page(qtbot,NetworkPage); p.update_snapshot(snapshot)
    assert p.chart.series['Download'][-1]==2 and p.chart.series['Upload'][-1]==1

def test_network_interface_formats(qtbot):
    p=page(qtbot,NetworkPage)
    assert p.normalize_interfaces({'eth0':{'is_up':True}})==[{'name':'eth0','is_up':True}]
    assert p.interface_is_up({'status':'down'}) is False

def test_process_dashboard(qtbot,snapshot):
    p=page(qtbot,ProcessPage); p.update_snapshot(snapshot)
    assert p.table.rowCount()==2
    assert p.total_card.value_label.text()=='2'
    assert p.worker_status.text_label.text()=='Process data ready'

@pytest.mark.parametrize('mode,pid',[('top_cpu',10),('top_memory',20)])
def test_process_modes(qtbot,snapshot,mode,pid):
    p=page(qtbot,ProcessPage); p.update_snapshot(snapshot)
    p.mode_selector.setCurrentIndex(p.mode_selector.findData(mode))
    assert p.table.rowCount()==1
    assert p.table.get_filtered_processes()[0]['pid']==pid

def test_process_same_timestamp(qtbot,snapshot,monkeypatch):
    p=page(qtbot,ProcessPage); p.update_snapshot(snapshot)
    mock=MagicMock(); monkeypatch.setattr(p.table,'set_processes',mock)
    p.update_snapshot(snapshot); mock.assert_not_called()

def test_process_error(qtbot,snapshot):
    p=page(qtbot,ProcessPage); snapshot['process_metadata']['error']='offline'; p.update_snapshot(snapshot)
    assert 'error' in p.worker_status.text_label.text().lower()

@pytest.fixture
def history(qtbot):
    p=page(qtbot,HistoryPage)
    yield p
    p.request_shutdown()
    assert p.controller.wait(3000)

def history_result():
    t=datetime(2026,12,11,12)
    return dict(start_time=t,end_time=t+timedelta(minutes=1),cpu=[],memory=[],disk=[],network=[])

def test_history_empty(history):
    history.display_history(history_result())
    assert history.snapshot_card.value_label.text()=='0'
    assert 'No data' in history.query_status.text_label.text()

def test_history_statistics(history):
    r=history_result(); t=r['start_time']; base=dict(snapshot_id=1,collected_at=t)
    r['cpu']=[dict(base,usage_percent=20)]; r['memory']=[dict(base,ram_usage_percent=60)]
    r['disk']=[dict(base,total_bytes=100,used_bytes=40),dict(base,total_bytes=300,used_bytes=60)]
    r['network']=[dict(base,download_speed=1048576,upload_speed=0)]
    history.display_history(r)
    assert history.snapshot_card.value_label.text()=='1'
    assert history.cpu_card.value_label.text()=='20.00%'
    assert history.memory_card.value_label.text()=='60.00%'
    assert history.statistics_table.rowCount()==5
    assert history.aggregate_disk_usage(r['disk'])[0]['usage_percent']==25

def test_history_error(history):
    history.on_query_error('offline')
    assert history.snapshot_card.value_label.text()=='--'
    assert history.statistics_table.rowCount()==0
    assert history.result_label.text()=='offline'

def test_history_custom_range(history):
    history.range_selector.setCurrentIndex(history.range_selector.findText('Custom'))
    assert history.start_input.isEnabled() and history.end_input.isEnabled()

def test_history_preset(history):
    history.range_selector.setCurrentIndex(history.range_selector.findText('Last Hour'))
    assert history.start_input.dateTime().secsTo(history.end_input.dateTime())==3600
    assert not history.start_input.isEnabled()

def test_history_invalid_range(history,monkeypatch):
    history.on_systems_ready([dict(hostname='test',system_id=1)])
    history.range_selector.setCurrentIndex(history.range_selector.findText('Custom'))
    history.start_input.setDateTime(history.end_input.dateTime())
    mock=MagicMock(); monkeypatch.setattr(history.controller,'load_history',mock)
    history.load_history(); mock.assert_not_called()
    assert 'Invalid time range' in history.query_status.text_label.text()

def test_history_relative_query_refresh(history,monkeypatch):
    history.on_systems_ready([dict(hostname='test',system_id=1)])
    history.range_selector.setCurrentIndex(history.range_selector.findText('Last Hour'))
    history.end_input.setDateTime(history.end_input.dateTime().addDays(-2))
    mock=MagicMock(return_value=True); monkeypatch.setattr(history.controller,'load_history',mock)
    history.load_history(); _,start,end=mock.call_args.args
    assert (end-start).total_seconds()==3600
    assert abs((datetime.now(timezone.utc).replace(tzinfo=None)-end).total_seconds())<10

def test_history_controller_query(qtbot,monkeypatch):
    import ui.controllers.history_controller as module
    repo=MagicMock()
    for name in ('cpu','memory','disk','network'): getattr(repo,f'get_{name}_history').return_value=[]
    monkeypatch.setattr(module,'HistoricalRepository',lambda:repo)
    c=HistoryController(); t=datetime(2026,12,11)
    try:
        with qtbot.waitSignal(c.history_ready,timeout=3000) as signal:
            assert c.load_history(1,t,t+timedelta(hours=1))
        assert signal.args[0]['system_id']==1
        assert signal.args[0]['cpu']==[]
        repo.get_cpu_history.assert_called_once_with(1,t,t+timedelta(hours=1))
    finally:
        c.requestInterruption(); assert c.wait(3000)
