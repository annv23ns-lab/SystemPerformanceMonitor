import pytest
from PySide6.QtCore import QModelIndex, Qt
from ui.models.process_table_model import ProcessTableModel
from ui.widgets.process_table import ProcessTable

pytestmark=pytest.mark.gui

@pytest.fixture
def processes():
    return [dict(pid=2,name='python.exe',cpu_percent=9,memory_percent=1,memory_rss=3*1048576,threads=2,create_time=1),dict(pid=10,name='Code.exe',cpu_percent=100,memory_percent=2,memory_rss=20*1048576,threads=10,create_time=2),dict(pid=3,name='Explorer.exe',cpu_percent=20,memory_percent=3,memory_rss=5*1048576,threads=3,create_time=3)]

@pytest.fixture
def table(qtbot,processes):
    t=ProcessTable(); qtbot.addWidget(t); t.set_processes(processes); return t

def test_model_dimensions(qapp,processes):
    m=ProcessTableModel(); m.replace_processes(processes)
    assert m.rowCount()==3 and m.columnCount()==7
    assert m.rowCount(m.index(0,0))==0

def test_model_roles(qapp,processes):
    m=ProcessTableModel(); m.replace_processes(processes)
    assert m.data(m.index(0,4))=='3.00'
    assert m.data(m.index(0,4),m.SORT_ROLE)==3
    assert m.data(m.index(0,0),m.ID_ROLE)==(2,1)
    assert m.data(QModelIndex()) is None

def test_model_headers(qapp):
    m=ProcessTableModel()
    assert [m.headerData(i,Qt.Orientation.Horizontal) for i in range(7)]==list(m.HEADERS)

@pytest.mark.parametrize('query,pids',[('PYTHON',[2]),('10',[10]),(' explorer ',[3]),('absent',[]),('',[10,3,2])])
def test_search(table,query,pids):
    table.set_search_query(query)
    assert [p['pid'] for p in table.get_filtered_processes()]==pids
    assert table.rowCount()==len(pids)

def test_clear_search(table):
    table.set_search_query('python'); table.set_search_query(''); assert table.rowCount()==3

@pytest.mark.parametrize('column,order,pids',[(0,Qt.SortOrder.AscendingOrder,[2,3,10]),(2,Qt.SortOrder.DescendingOrder,[10,3,2]),(4,Qt.SortOrder.AscendingOrder,[2,3,10]),(6,Qt.SortOrder.DescendingOrder,[10,3,2])])
def test_numeric_sort(table,column,order,pids):
    table.sortByColumn(column,order)
    assert [p['pid'] for p in table.get_filtered_processes()]==pids

def test_memory_sort(table):
    table.sort_by_memory(); assert [p['pid'] for p in table.get_filtered_processes()]==[10,3,2]

def test_selection_preserved(table,processes):
    table.selectRow(0); assert table._selected_identity()==(10,2)
    table.set_processes(list(reversed(processes)))
    assert table._selected_identity()==(10,2)

def test_reused_pid_not_selected(table,processes):
    table.selectRow(0)
    table.set_processes([dict(p,create_time=999) if p['pid']==10 else p for p in processes])
    assert table._selected_identity() is None

def test_empty(table):
    table.set_processes([]); assert table.rowCount()==0
