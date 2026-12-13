from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from services.academic_analytics import AcademicAnalyticsService
from services.academic_visualization import AcademicVisualizationService as V, CHARTS
from visualize_history import export_analysis

START = datetime(2026, 12, 11)
END = START + timedelta(minutes=15)


def row(sid, seconds, **data):
    return dict(snapshot_id=sid, collected_at=START+timedelta(seconds=seconds), **data)


@pytest.fixture
def analysis():
    return AcademicAnalyticsService.analyze_records(1, START, END,
        cpu=[row(1, 0, usage_percent=0), row(2, 600, usage_percent=100)],
        memory=[row(1, 0, ram_usage_percent=80, swap_total=0),
                row(2, 600, ram_usage_percent=60, swap_total=0)],
        disk=[], network=[row(1, 0, upload_speed=0, download_speed=1048576),
                          row(2, 600, upload_speed=1048576, download_speed=2097152)])


@pytest.mark.parametrize('chart', CHARTS)
def test_figures_draw(analysis, chart):
    fig = V.create_figure(analysis, chart)
    assert isinstance(fig, Figure)
    FigureCanvasAgg(fig).draw()
    assert fig.axes[0].get_title()


@pytest.mark.parametrize('chart', CHARTS)
def test_empty_figures_draw(chart):
    a = AcademicAnalyticsService.analyze_records(1, START, END, cpu=[], memory=[], disk=[], network=[])
    fig = V.create_figure(a, chart)
    FigureCanvasAgg(fig).draw()


def test_trends_preserve_missing_buckets(analysis):
    ax = V.create_figure(analysis, 'resource_trends').axes[0]
    assert len(ax.lines)==4
    np.testing.assert_allclose(ax.lines[0].get_ydata(), [0, np.nan, 100], equal_nan=True)
    assert ax.get_ylim() == (0, 100)


def test_network_units(analysis):
    ax = V.create_figure(analysis, 'network_trends').axes[0]
    assert ax.get_ylabel() == 'MiB/s'
    np.testing.assert_allclose(ax.lines[1].get_ydata(), [1, np.nan, 2], equal_nan=True)


def test_means_only_valid(analysis):
    ax = V.create_figure(analysis, 'resource_means').axes[0]
    assert [p.get_height() for p in ax.patches] == [50,70]
    assert sum(t.get_text()=='N/A' for t in ax.texts)==2


def test_histogram_includes_100(analysis):
    ax = V.create_figure(analysis, 'histogram').axes[0]
    assert [p.get_height() for p in ax.patches] == [1]+[0]*8+[1]


def test_correlation_undefined_and_pair_counts(analysis):
    ax = V.create_figure(analysis, 'correlation').axes[0]
    matrix = ax.images[0].get_array()
    assert matrix[0,1] == pytest.approx(-1)
    assert np.ma.is_masked(matrix[2,2])
    assert 'N/A\nn=0' in [t.get_text() for t in ax.texts]
    assert ax.images[0].get_clim()==(-1,1)


def test_no_mutation(analysis):
    before = analysis.samples.copy(deep=True)
    for chart in CHARTS:
        V.create_figure(analysis, chart)
    assert analysis.samples.equals(before)


@pytest.mark.parametrize('chart,metric',[('unknown','cpu'),('histogram','upload')])
def test_invalid_chart(analysis,chart,metric):
    with pytest.raises(ValueError): V.create_figure(analysis,chart,metric=metric)


def test_png_exclusive_and_canvas_restored(analysis,tmp_path):
    fig = V.create_figure(analysis,'histogram')
    old=fig.canvas; path=tmp_path/'test.png'
    assert V.save_png(fig,path)==path
    data=path.read_bytes()
    assert data.startswith(b'\x89PNG\r\n\x1a\n') and fig.canvas is old
    with pytest.raises(FileExistsError): V.save_png(fig,path)
    assert path.read_bytes()==data


@pytest.mark.parametrize('suffix,dpi',[('.jpg',150),('.png',71),('.png',301),('.png',True)])
def test_invalid_export(analysis,tmp_path,suffix,dpi):
    path=tmp_path/('bad'+suffix)
    with pytest.raises(ValueError): V.save_png(V.create_figure(analysis,'histogram'),path,dpi=dpi)
    assert not path.exists()


def test_partial_export_removed(analysis,tmp_path,monkeypatch):
    def fail(self,output,**kw):
        output.write(b'partial')
        raise OSError('write failed')
    monkeypatch.setattr(FigureCanvasAgg,'print_figure',fail)
    path=tmp_path/'bad.png'; fig=V.create_figure(analysis,'histogram'); old=fig.canvas
    with pytest.raises(OSError): V.save_png(fig,path)
    assert not path.exists() and fig.canvas is old


def test_export_suite(analysis,tmp_path):
    folder=tmp_path/'charts'
    paths=export_analysis(analysis,folder,metric='ram')
    assert len(paths)==6 and len(list(folder.glob('*.png')))==6
    assert (folder/'histogram_ram.png').exists()
    assert all(p.read_bytes().startswith(b'\x89PNG\r\n\x1a\n') for p in paths)
    with pytest.raises(FileExistsError): export_analysis(analysis,folder)


@pytest.mark.parametrize('size', [(6, 3), (10.5, 3.3), (9, 5.4)])
def test_correlation_cell_annotations_fit(analysis, size):
    # Large pair counts exercise annotation width independently of SQL.
    from dataclasses import replace
    a = replace(analysis, pair_counts=analysis.pair_counts * 100000)
    fig = V.create_figure(a, 'correlation')
    fig.set_size_inches(*size)
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    ax = fig.axes[0]
    assert ax.get_aspect() == 'auto'
    renderer = canvas.get_renderer()
    for text in ax.texts:
        j, i = text.get_position()
        x0, y0 = ax.transData.transform((j - .5, i - .5))
        x1, y1 = ax.transData.transform((j + .5, i + .5))
        bounds = text.get_window_extent(renderer)
        assert min(x0, x1) <= bounds.x0 <= bounds.x1 <= max(x0, x1)
        assert min(y0, y1) <= bounds.y0 <= bounds.y1 <= max(y0, y1)
