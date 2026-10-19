"""Chart rendering against the synthetic season.

Drawing is checked for the things that can actually break -- a real PNG
on disk, the full 38-gameweek axis, lines that stop at the last settled
gameweek -- rather than pixel comparisons, which break on any matplotlib
or font upgrade.
"""
import matplotlib.pyplot as plt

from draft_fpl_analysis import analysis, charts

PNG_MAGIC = b'\x89PNG\r\n\x1a\n'


def read_axes(season, table_fn=analysis.h2h_table):
    """Build the figure and hand back its axes without saving."""
    history = analysis.position_history(season, table_fn)
    fig, ax = plt.subplots()
    for index, entry_id in enumerate(season.entry_ids):
        by_gw = history[entry_id]
        gws = sorted(by_gw)
        ax.plot(gws, [by_gw[gw] for gw in gws], **charts._style(index))
    return fig, ax


class TestRendering:
    def test_writes_a_real_png(self, season, tmp_path):
        path = tmp_path / 'chart.png'
        charts.h2h_position_chart(season, path)
        assert path.exists()
        assert path.read_bytes().startswith(PNG_MAGIC)

    def test_returns_the_path_it_wrote(self, season, tmp_path):
        path = tmp_path / 'chart.png'
        assert charts.h2h_position_chart(season, path) == path

    def test_classic_chart_also_renders(self, season, tmp_path):
        path = tmp_path / 'classic.png'
        charts.classic_position_chart(season, path)
        assert path.read_bytes().startswith(PNG_MAGIC)

    def test_the_two_charts_differ(self, season, tmp_path):
        h2h = tmp_path / 'h2h.png'
        classic = tmp_path / 'classic.png'
        charts.h2h_position_chart(season, h2h)
        charts.classic_position_chart(season, classic)
        # Different rankings and different titles -> different images.
        assert h2h.read_bytes() != classic.read_bytes()


class TestAxes:
    def test_x_axis_spans_all_38_gameweeks(self, season, monkeypatch, tmp_path):
        """The axis covers the whole season even with two GWs played."""
        captured = {}
        original = charts.plt.subplots

        def spy(*args, **kwargs):
            fig, ax = original(*args, **kwargs)
            captured['ax'] = ax
            return fig, ax

        monkeypatch.setattr(charts.plt, 'subplots', spy)
        charts.h2h_position_chart(season, tmp_path / 'axis.png')

        low, high = sorted(captured['ax'].get_xlim())
        assert low <= 1 and high >= charts.TOTAL_GWS

    def test_lines_stop_after_the_last_settled_gameweek(self, season):
        """Only GW1 and GW2 are settled; nothing is drawn beyond them."""
        fig, ax = read_axes(season)
        for line in ax.lines:
            assert max(line.get_xdata()) == season.current_gw
        plt.close(fig)

    def test_one_line_per_manager(self, season):
        fig, ax = read_axes(season)
        assert len(ax.lines) == season.num_teams
        plt.close(fig)


class TestEdgeCases:
    def test_season_with_no_settled_gameweeks_still_renders(
            self, managers, rosters, players, tmp_path):
        """Before GW1 settles there is nothing to plot, but no crash."""
        from draft_fpl_analysis.data import Season

        empty = Season(managers=managers, rosters=rosters, players=players,
                       subs={}, matches=[], standings=[], fetched_at='n/a')
        path = tmp_path / 'empty.png'
        charts.h2h_position_chart(empty, path)
        assert path.read_bytes().startswith(PNG_MAGIC)

    def test_styles_are_stable_per_manager(self):
        """Both charts must colour a manager identically."""
        assert charts._style(0) == charts._style(0)
        assert charts._style(0)['color'] != charts._style(1)['color']

    def test_palette_covers_every_manager(self, season):
        assert len(charts.PALETTE) >= season.num_teams
        assert len(charts.MARKERS) >= season.num_teams
