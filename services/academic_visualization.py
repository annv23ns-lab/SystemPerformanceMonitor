"""On-demand Matplotlib figures from a read-only AcademicAnalysis result.

No pyplot, Qt, database access or global backend selection. A GUI can attach
FigureCanvasQTAgg later; PNG export uses a separate Agg canvas.
"""
from pathlib import Path
from datetime import timezone

import matplotlib.dates as mdates
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from services.academic_analytics import AcademicAnalysis, METRICS

PERCENT_METRICS = ('cpu', 'ram', 'swap', 'disk')
NETWORK_METRICS = ('upload', 'download')
LABELS = {'cpu': 'CPU', 'ram': 'RAM', 'swap': 'Swap', 'disk': 'Disk',
          'upload': 'Upload', 'download': 'Download'}
COLORS = ('#2563eb', '#d97706', '#7c3aed', '#0f766e')
CHARTS = ('resource_trends', 'network_trends', 'resource_means',
          'histogram', 'boxplot', 'correlation')


class AcademicVisualizationService:
    @staticmethod
    def create_figure(analysis: AcademicAnalysis, chart: str, *, metric='cpu') -> Figure:
        """Return a fresh figure; caller owns it and can embed it in Qt."""
        if chart not in CHARTS:
            raise ValueError(f'Unknown chart: {chart}')
        if chart == 'histogram' and metric not in PERCENT_METRICS:
            raise ValueError('Histogram requires cpu, ram, swap or disk')
        fig = Figure(figsize=(9, 5.4), layout='constrained', facecolor='white')
        ax = fig.add_subplot(111)
        fig.suptitle(f'System {analysis.system_id} | {analysis.start:%Y-%m-%d %H:%M} to '
                     f'{analysis.end:%Y-%m-%d %H:%M} UTC', fontsize=10)
        if chart in ('resource_trends', 'network_trends'):
            AcademicVisualizationService._trends(ax, analysis, chart == 'network_trends')
        elif chart == 'resource_means':
            AcademicVisualizationService._means(ax, analysis)
        elif chart == 'histogram':
            AcademicVisualizationService._histogram(ax, analysis, metric)
        elif chart == 'boxplot':
            AcademicVisualizationService._boxplot(ax, analysis)
        else:
            AcademicVisualizationService._correlation(fig, ax, analysis)
        return fig

    @staticmethod
    def _empty(ax, message='No valid data in selected range'):
        ax.text(.5, .5, message, transform=ax.transAxes, ha='center', va='center',
                color='#475569', bbox=dict(facecolor='white', edgecolor='none', alpha=.9))

    @staticmethod
    def _trends(ax, a, network):
        names = NETWORK_METRICS if network else PERCENT_METRICS
        factor = 1024**2 if network else 1
        for i, name in enumerate(names):
            # NaN deliberately breaks lines across empty buckets. Markers make
            # isolated nonempty buckets visible without interpolation.
            values = a.bucket_means[name].to_numpy(dtype=float) / factor
            ax.plot(a.bucket_means.index.to_pydatetime(), values, color=COLORS[i],
                    marker='.', markersize=3, linewidth=1.3, label=LABELS[name])
        ax.set_title(f'{"Network" if network else "Resource"} trends | {a.bucket_seconds}s bucket means')
        ax.set_ylabel('MiB/s' if network else 'Usage (%)')
        ax.set_xlabel('Bucket start (UTC)')
        if not network:
            ax.set_ylim(0, 100)
        else:
            ax.set_ylim(bottom=0)
        locator = mdates.AutoDateLocator(minticks=3, maxticks=7, tz=timezone.utc)
        ax.xaxis.set_major_locator(locator)
        ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator, tz=timezone.utc))
        ax.set_xlim(a.start.replace(tzinfo=timezone.utc), a.end.replace(tzinfo=timezone.utc))
        ax.grid(axis='y', alpha=.2)
        ax.legend(loc='upper right', ncols=2)
        if not np.isfinite(a.bucket_means[list(names)].to_numpy(dtype=float)).any():
            AcademicVisualizationService._empty(ax)

    @staticmethod
    def _means(ax, a):
        ax.set_title('Sample-weighted mean resource usage')
        ax.set_ylabel('Usage (%)')
        ax.set_xticks(range(4), [LABELS[n] for n in PERCENT_METRICS])
        ax.set_ylim(0, 115)
        ax.grid(axis='y', alpha=.2)
        for i, name in enumerate(PERCENT_METRICS):
            s = a.statistics[name]
            if s.mean is None:
                ax.text(i, 5, 'N/A', ha='center', color='#475569')
            else:
                ax.bar(i, s.mean, color=COLORS[i], width=.6)
                ax.text(i, s.mean + 2, f'{s.mean:.2f}%\nn={s.sample_count}',
                        ha='center', va='bottom', fontsize=9)

    @staticmethod
    def _histogram(ax, a, metric):
        d = a.distributions[metric]
        ax.set_title(f'{LABELS[metric]} usage distribution | n={d.count}')
        ax.set_xlabel('Usage (%)')
        ax.set_ylabel('Sample count')
        ax.set_xlim(0, 100)
        ax.set_xticks(range(0, 101, 10))
        ax.grid(axis='y', alpha=.2)
        if d.counts:
            ax.bar(d.edges[:-1], d.counts, width=np.diff(d.edges), align='edge',
                   color=COLORS[PERCENT_METRICS.index(metric)], edgecolor='white')
            ax.set_ylim(bottom=0)
            ax.yaxis.get_major_locator().set_params(integer=True)
        else:
            AcademicVisualizationService._empty(ax)

    @staticmethod
    def _boxplot(ax, a):
        ax.set_title('Resource distributions | Tukey whiskers (1.5 IQR)')
        ax.set_ylabel('Usage (%)')
        ax.set_ylim(0, 100)
        ax.grid(axis='y', alpha=.2)
        labels = []
        for i, name in enumerate(PERCENT_METRICS, 1):
            v = a.samples[name].to_numpy(dtype=float)
            v = v[np.isfinite(v)]
            labels.append(f'{LABELS[name]}\n(n={len(v)})')
            if len(v):
                ax.boxplot([v], positions=[i], widths=.5, manage_ticks=False,
                           patch_artist=True, showfliers=False,
                           boxprops=dict(facecolor=COLORS[i-1], alpha=.35))
            else:
                ax.text(i, 5, 'N/A', ha='center', color='#475569')
        ax.set_xticks(range(1, 5), labels)
        ax.set_xlim(.5, 4.5)
        ax.set_xlabel('Outlier markers omitted for readability; samples retained in statistics')

    @staticmethod
    def _correlation(fig, ax, a):
        names = list(METRICS)
        matrix = a.correlation.loc[names, names].to_numpy(dtype=float)
        counts = a.pair_counts.loc[names, names].to_numpy()
        # Fill the available rectangular canvas instead of shrinking a square
        # matrix against the right-hand colorbar in a wide dialog.
        image = ax.imshow(np.ma.masked_invalid(matrix), cmap='RdBu', vmin=-1, vmax=1,
                          aspect='auto', interpolation='nearest')
        image.set_cmap(image.cmap.with_extremes(bad='#e2e8f0'))
        ax.set_xticks(range(len(names)), [LABELS[n] for n in names], rotation=30, ha='right')
        ax.set_yticks(range(len(names)), [LABELS[n] for n in names])
        for i in range(len(names)):
            for j in range(len(names)):
                v = matrix[i, j]
                text = f'{v:.3f}' if np.isfinite(v) else 'N/A'
                ax.text(j, i, f'{text}\nn={counts[i,j]}', ha='center', va='center', fontsize=8,
                        color='white' if np.isfinite(v) and abs(v) > .65 else '#172033')
        fig.colorbar(image, ax=ax, label='Pearson r', shrink=.8)
        ax.set_title('Pearson correlation | pairwise complete samples')

    @staticmethod
    def save_png(figure: Figure, destination, *, dpi=150) -> Path:
        """Exclusive create; do not overwrite an existing file. Remove partial output on failure."""
        path = Path(destination)
        if path.suffix.lower() != '.png':
            raise ValueError('PNG output requires a .png extension')
        if type(dpi) is not int or not 72 <= dpi <= 300:
            raise ValueError('dpi must be an integer from 72 to 300')
        # Restore an existing Qt canvas when exporting a GUI-owned figure.
        previous_canvas = figure.canvas
        with path.open('xb') as output:
            try:
                canvas = FigureCanvasAgg(figure)
                canvas.print_figure(output, format='png', dpi=dpi)
            except BaseException:
                output.close()
                path.unlink()
                raise
            finally:
                figure.set_canvas(previous_canvas)
        return path
