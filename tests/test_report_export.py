from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
import csv
import sys
from types import ModuleType
from unittest.mock import MagicMock

import pytest
from openpyxl import load_workbook
from services.analytics_service import MetricStatistics
from services.report_service import PerformanceReport, MetricReport, AlertSummary
from services.report_export import ReportExporter, _csv_safe


@pytest.fixture
def report():
    start = datetime(2026, 12, 11)
    stat = MetricStatistics('%', 3, 0, 85, 95, 90.125, 90, 95, 4.2)
    m = MetricReport('cpu', stat, 2, 1, 1, 0, start, start+timedelta(seconds=10), -1.25, 0, None, 1, 85)
    swap = replace(m, name='memory.swap', statistics=MetricStatistics('%', 0, 3, None, None, None, None, None, None), first_valid_at=None, last_valid_at=None, mean_change=None, empty_buckets=0, unavailable_buckets=2, trend_invalid_samples=3, high_load_runs=0, historical_threshold=80)
    a = AlertSummary(2, False, (('activation',1),('severity_change',0),('recovery',1)), (('normal',1),('warning',1),('critical',0)), 1,1,1)
    return PerformanceReport(1,start,start+timedelta(minutes=10),start+timedelta(hours=1),300,15,3,(('cpu',3),('memory',3),('disk',6),('network',3)),(m,swap),a)


def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def test_csv_values(report,tmp_path):
    path=ReportExporter.export(report,tmp_path/'r.csv')
    assert path.read_bytes().startswith(b'\xef\xbb\xbf')
    rows=read_csv(path)
    values={(r['Section'],r['Item'],r['Field']):r['Value'] for r in rows}
    assert float(values['Statistics','cpu','Mean'])==90.125
    assert values['Statistics','memory.swap','Mean']==''
    assert values['Trends','cpu','Mean change']=='-1.25'
    assert values['Alerts','Events included','Value']=='2'
    assert values['Alerts','Acknowledged','Value']=='1'
    assert 'UTC' in values['Summary','Start (inclusive)','Value']
    assert len({r['Section'] for r in rows})==5


def test_xlsx_values(report,tmp_path):
    path=ReportExporter.export(report,tmp_path/'r.xlsx')
    with path.open('rb') as f:
        w=load_workbook(f)
    assert w.sheetnames==['Summary','Statistics','Trends','Alerts','Notes']
    assert w['Summary']['B2'].value=='1'
    assert w['Statistics']['H2'].value==90.125
    assert w['Statistics']['H2'].data_type=='n'
    assert w['Statistics']['H3'].value is None
    assert w['Statistics']['C3'].value==0
    assert w['Trends']['I2'].value==-1.25
    assert w['Trends']['K2'].value is None
    assert w['Statistics'].freeze_panes=='B2'
    assert w['Statistics'].auto_filter.ref=='A1:K3'
    assert w['Alerts']['B2'].value==2
    w.close()


@pytest.mark.parametrize('value',['=2+2','+2+2','-2+2','@SUM(A1)','  =2','\tfoo','\nfoo','＝2'])
def test_csv_formula_protection(value):
    assert _csv_safe(value)=="'"+value


def test_formula_and_comma_roundtrip(report,tmp_path):
    report=replace(report,metrics=(replace(report.metrics[0],name='=SUM(1,2)'),))
    rows=read_csv(ReportExporter.export(report,tmp_path/'r.csv'))
    assert any(r['Item']=="'=SUM(1,2)" for r in rows)
    w=load_workbook(ReportExporter.export(report,tmp_path/'r.xlsx'))
    assert w['Statistics']['A2'].value=='=SUM(1,2)'
    assert w['Statistics']['A2'].data_type=='s'
    assert not any(c.data_type=='f' for sheet in w for row in sheet for c in row)
    w.close()


@pytest.mark.parametrize('extension',['.csv','.xlsx'])
def test_no_overwrite(report,tmp_path,extension):
    path=tmp_path/('r'+extension)
    path.write_bytes(b'existing')
    with pytest.raises(FileExistsError): ReportExporter.export(report,path)
    assert path.read_bytes()==b'existing'


def test_wrong_extension(report,tmp_path):
    with pytest.raises(ValueError): ReportExporter.export(report,tmp_path/'r.txt')
    assert not list(tmp_path.iterdir())


def test_export_failure_no_file(report,tmp_path,monkeypatch):
    import services.report_export as m
    def fail(_): raise RuntimeError('render failure')
    monkeypatch.setattr(m,'_xlsx_bytes',fail)
    with pytest.raises(RuntimeError): ReportExporter.export(report,tmp_path/'r.xlsx')
    assert not list(tmp_path.iterdir())


def test_truncation_and_disabled_threshold(report,tmp_path):
    report=replace(report,alerts=replace(report.alerts,truncated=True),metrics=(replace(report.metrics[0],historical_threshold=None),))
    w=load_workbook(ReportExporter.export(report,tmp_path/'r.xlsx'))
    assert w['Alerts']['B3'].value=='Yes'
    assert w['Trends']['L2'].value is None
    assert w['Trends']['M2'].value is None
    assert any('truncated' in c[0].value for c in w['Notes'].iter_rows(min_row=2))
    w.close()


def test_large_system_id(report,tmp_path):
    report=replace(report,system_id=2**64-1)
    w=load_workbook(ReportExporter.export(report,tmp_path/'r.xlsx'))
    assert w['Summary']['B2'].value==str(2**64-1)
    assert w['Summary']['B2'].data_type=='s'
    w.close()


def test_cli(report,tmp_path,monkeypatch):
    import export_report
    for name,cls in [('historical_repository','HistoricalRepository'),('alert_repository','AlertRepository')]:
        m=ModuleType('database.'+name)
        setattr(m,cls,MagicMock())
        monkeypatch.setitem(sys.modules,m.__name__,m)
    generate=MagicMock(return_value=report)
    monkeypatch.setattr(export_report.ReportService,'generate',generate)
    path=tmp_path/'cli.csv'
    monkeypatch.setattr(sys,'argv',['export_report.py','--start',report.start.isoformat(),'--end',report.end.isoformat(),'--output',str(path)])
    assert export_report.main()==0
    generate.assert_called_once_with(1,report.start,report.end)
    assert path.exists()
    assert export_report.main()==1
    generate.assert_called_once()
