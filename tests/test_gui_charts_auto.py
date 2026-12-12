import math
from types import SimpleNamespace
import numpy as np
import pytest
from ui.widgets.realtime_chart import RealtimeChart
from ui.widgets.core_usage_chart import CoreUsageChart
from ui.widgets.chart_history import ChartHistory
from ui.widgets.historical_chart import HistoricalChart

pytestmark=pytest.mark.gui

@pytest.fixture
def chart(qtbot):
    c=RealtimeChart('Test',max_points=3); qtbot.addWidget(c)
    c.add_series('CPU'); c.add_series('Memory'); return c

def test_realtime_limit(chart):
    for i in range(5): chart.append_data('CPU',i)
    assert list(chart.series['CPU'])==[2,3,4]
    x,y=chart.curves['CPU'].getData()
    np.testing.assert_array_equal(x,[-2,-1,0]); np.testing.assert_array_equal(y,[2,3,4])

def test_realtime_independent(chart):
    chart.append_data('CPU',10); chart.append_data('Memory',20)
    assert list(chart.series['CPU'])==[10]
    assert list(chart.series['Memory'])==[20]

def test_realtime_nan(chart):
    chart.append_data('CPU',10); chart.append_data('CPU',math.nan)
    assert math.isnan(chart.series['CPU'][-1])

def test_realtime_clear(chart):
    chart.append_data('CPU',10); chart.clear_data()
    assert not chart.series['CPU'] and not chart.series['Memory']

def test_realtime_duplicate_series(chart):
    curve=chart.curves['CPU']; chart.add_series('CPU')
    assert chart.curves['CPU'] is curve

def test_realtime_unknown(chart):
    with pytest.raises(KeyError): chart.append_data('unknown',1)

@pytest.mark.parametrize('value,expected',[(-1,0),(120,100),(45,45)])
def test_core_clamp(qtbot,value,expected):
    c=CoreUsageChart(0,max_points=3); qtbot.addWidget(c); c.update_usage(value)
    assert c.values[-1]==expected
    assert c.value_label.text()==f'{expected:.1f}%'

def test_core_nan(qtbot):
    c=CoreUsageChart(0); qtbot.addWidget(c); c.update_usage(math.nan)
    assert math.isnan(c.values[-1]); assert c.value_label.text()=='N/A'

def test_core_limit_clear(qtbot):
    c=CoreUsageChart(0,max_points=3); qtbot.addWidget(c)
    for i in range(5): c.update_usage(i)
    assert list(c.values)==[2,3,4]
    c.clear_data(); assert not c.values and c.value_label.text()=='--%'

def sample(n):
    return {'cpu':{'usage_percent':n,'per_core_usage':[n,n+1]},'memory':{'ram':{'usage_percent':50},'swap':{'total':0,'usage_percent':0}},'disk':{'io':{'read_speed':1048576}},'network':{'io':{'download_speed':2097152}}}

def test_history_bounded():
    h=ChartHistory(3)
    for i in range(5): h.append(sample(i))
    assert [s.cpu for s in h.samples]==[2,3,4]
    assert h.samples[-1].read==1 and h.samples[-1].download==2
    assert math.isnan(h.samples[-1].swap)

def test_history_copies_numeric_data():
    h=ChartHistory(); s=sample(5); h.append(s); s['cpu']['per_core_usage'][0]=99
    assert h.samples[0].per_core==(5,6)

def test_history_restore_no_duplicates(chart):
    h=ChartHistory(3)
    for i in range(3): h.append(sample(i))
    for _ in range(2): h.restore('Overview',SimpleNamespace(chart=chart))
    assert list(chart.series['CPU'])==[0,1,2]
    assert list(chart.series['Memory'])==[50,50,50]

def test_history_empty_restore(chart):
    chart.append_data('CPU',9); ChartHistory().restore('Overview',SimpleNamespace(chart=chart))
    assert list(chart.series['CPU'])==[9]

def test_history_restore_core(qtbot,chart):
    h=ChartHistory(3); h.append(sample(1)); h.append(sample(2))
    core=CoreUsageChart(0,max_points=3); qtbot.addWidget(core)
    h.restore('CPU',SimpleNamespace(total_chart=chart,core_charts=[core]))
    assert list(core.values)==[1,2]
    assert list(chart.series['CPU'])==[1,2]

def test_historical_chart(qtbot):
    c=HistoricalChart('History'); qtbot.addWidget(c); c.add_series('CPU')
    c.set_series_data('CPU',[1700000000,1700000005],[10,20])
    x,y=c.curves['CPU'].getData(); np.testing.assert_array_equal(y,[10,20]); assert len(x)==2
    c.clear_data(); x,y=c.curves['CPU'].getData(); assert x is None or len(x)==0

def test_historical_unknown(qtbot):
    c=HistoricalChart('History'); qtbot.addWidget(c)
    with pytest.raises(KeyError): c.set_series_data('unknown',[],[])
