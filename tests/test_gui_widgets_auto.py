import pytest
from ui.widgets.metric_card import MetricCard
from ui.widgets.status_indicator import StatusIndicator
from ui.widgets.responsive_metric_grid import ResponsiveMetricGrid
from ui.widgets.database_status_card import DatabaseStatusCard

pytestmark = pytest.mark.gui

@pytest.mark.parametrize('value,expected', [(-10,0),(0,0),(65.7,66),(100,100),(120,100)])
def test_metric_progress(qtbot,value,expected):
    card=MetricCard('CPU'); qtbot.addWidget(card)
    card.update_metric('65.7%', 'sample', value)
    assert card.value_label.text()=='65.7%'
    assert card.subtitle_label.text()=='sample'
    assert card.progress_bar.value()==expected

def test_metric_no_progress(qtbot):
    card=MetricCard('Network',show_progress=False); qtbot.addWidget(card)
    card.show()
    assert card.progress_bar.isHidden()
    card.set_value(12); assert card.value_label.text()=='12'

@pytest.mark.parametrize('state,color', list(StatusIndicator.STATES.items())+[('unknown','#94A3B8')])
def test_status(qtbot,state,color):
    widget=StatusIndicator(); qtbot.addWidget(widget)
    widget.set_status('Test',state)
    assert widget.text_label.text()=='Test'
    assert color in widget.dot.styleSheet()
    assert color in widget.text_label.styleSheet()

@pytest.mark.parametrize('width,columns',[(800,2),(1000,4)])
def test_responsive_grid(qtbot,width,columns):
    cards=[MetricCard(str(i)) for i in range(4)]
    grid=ResponsiveMetricGrid(cards,breakpoint=900); qtbot.addWidget(grid)
    grid.resize(width,350); grid.show()
    qtbot.waitUntil(lambda: grid.current_columns==columns)
    for i,card in enumerate(cards):
        assert grid.grid.itemAtPosition(i//columns,i%columns).widget() is card

def test_responsive_transition(qtbot):
    grid=ResponsiveMetricGrid([MetricCard(str(i)) for i in range(4)])
    qtbot.addWidget(grid); grid.resize(1100,350); grid.show()
    qtbot.waitUntil(lambda: grid.current_columns==4)
    grid.resize(800,350)
    qtbot.waitUntil(lambda: grid.current_columns==2)
    assert grid.grid.count()==4

def test_database_default(qtbot):
    card=DatabaseStatusCard(); qtbot.addWidget(card); card.update_statistics({})
    assert card.success_card.value_label.text()=='0'
    assert card.info_labels['last_snapshot_id'].text()=='--'
    assert card.info_labels['last_error'].text()=='None'

def test_database_retry(qtbot):
    card=DatabaseStatusCard(); qtbot.addWidget(card)
    card.update_statistics(dict(submitted_snapshots=5,pending_snapshots=4,in_flight_snapshots=1,retry_attempts=4,is_running=True,last_error='offline'))
    card.set_status('Retrying connection','warning')
    assert card.pending_card.subtitle_label.text()=='4 / 20 queue slots'
    assert card.info_labels['in_flight_snapshots'].text()=='1'
    assert card.info_labels['retry_attempts'].text()=='4'
    assert card.info_labels['last_error'].text()=='offline'
    assert card.status.text_label.text()=='Retrying connection'

def test_database_recovery(qtbot):
    card=DatabaseStatusCard(); qtbot.addWidget(card)
    card.update_statistics(dict(successful_writes=5,recovered_snapshots=1,last_snapshot_id=12,last_write_time_ms=10.125,is_running=True))
    assert card.success_card.value_label.text()=='5'
    assert card.info_labels['recovered_snapshots'].text()=='1'
    assert card.info_labels['last_snapshot_id'].text()=='12'
    assert card.info_labels['last_error'].text()=='None'
