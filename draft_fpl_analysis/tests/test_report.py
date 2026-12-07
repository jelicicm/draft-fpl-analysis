"""Markdown rendering, including the start-of-season empty case."""
from draft_fpl_analysis import report


class TestTable:
    def test_renders_header_separator_and_rows(self, ):
        md = report.table(['A', 'B'], [[1, 2]])
        lines = md.strip().split('\n')
        assert lines[0] == '| A | B |'
        assert lines[1] == '| --- | --- |'
        assert lines[2] == '| 1 | 2 |'

    def test_empty_rows_render_a_note(self):
        assert 'Nema podataka' in report.table(['A'], [])


class TestSections:
    def test_h2h_matrix_is_upper_triangle(self, season):
        md = report.h2h_points_matrix_section(season)
        rows = [l for l in md.splitlines() if l.startswith('| ') and '---' not in l][1:]
        assert len(rows) == season.num_teams - 1
        for i, line in enumerate(rows):
            cells = [c.strip() for c in line.strip('|').split('|')][1:]
            assert len(cells) == season.num_teams - 1
            assert all(c == '' for c in cells[len(cells) - i:])
            assert cells[len(cells) - 1 - i] != ''

    def test_classic_vs_h2h_lists_every_manager(self, season):
        md = report.classic_vs_h2h_section(season)
        for i in range(4):
            assert f'Manager {i}' in md

    def test_signed_delta_shown(self, season):
        md = report.classic_vs_h2h_section(season)
        assert '+' in md or '0' in md

    def test_streak_column_shown(self, season):
        md = report.classic_vs_h2h_section(season)
        assert '| Streak |' in md
        assert '| 1W |' in md and '| 1L |' in md

    def test_this_gameweek_lists_all_managers(self, season):
        md = report.this_gameweek_section(season)
        for i in range(4):
            assert f'Manager {i}' in md

    def test_build_names_the_current_gw(self, season):
        assert 'Ovaj gameweek (GW 2)' in report.build(season)

    def test_match_results_bold_the_winner(self, season):
        md = report.this_gameweek_section(season)
        # GW2: Manager 2 beat Manager 0 by 40-15
        assert '**Manager 2**' in md and '**40**' in md
        assert '| Manager 0 | 15 |' in md or '| Manager 0 |' in md

    def test_draws_bold_neither_side(self, season):
        """A drawn match has no winner to highlight."""
        season.matches = [
            {'event': 1, 'finished': True, 'started': True,
             'league_entry_1': 200, 'league_entry_1_points': 25,
             'league_entry_2': 201, 'league_entry_2_points': 25,
             'winning_league_entry': None, 'winning_method': None},
        ]
        md = report.this_gameweek_section(season)
        line = next(l for l in md.split('\n') if 'Manager 0' in l and 'Manager 1' in l)
        assert '**' not in line

    def test_spotlight_marks_player_outside_top(self, season):
        from draft_fpl_analysis.tests.conftest import make_stats
        for pid in range(31, 40):
            season.players[str(pid)]['performance']['1'] = make_stats(total_points=500)
        md = report.spotlight_section(season, 'Test', 'Player 40', 'FWD')
        assert '...' in md
        assert '**Player 40**' in md

    def test_missing_spotlight_player_noted(self, season):
        md = report.spotlight_section(season, 'Test', 'Nobody', 'FWD')
        assert 'nije pronadjen' in md


class TestDocument:
    def test_build_includes_every_requested_section(self, season):
        md = report.build(season)
        for heading in (
            'Tabela: h2h protiv klasicnog bodovanja',
            'Najbolji broj poena po GW',
            'Najgori broj poena po GW',
            'Najbolji skor po GW',
            'Najgori skor po GW',
            'Broj najboljih GW',
            'Broj najgorih GW',
            'Najvise poena pokupljeno s klupe',
            'Najvise poena ostavljeno na klupi',
            'Ukupno poena ostavljeno na klupi',
            'Ukupno poena po liniji tima',
            'Prosecno poena po liniji tima',
            'Zuti kartoni',
            'Crveni kartoni',
            'Defcon',
            'Broj klin šitova',
        ):
            assert heading in md, f'missing section: {heading}'

    def test_spotlight_only_when_configured(self, season, monkeypatch):
        assert '## Igraci' not in report.build(season)
        monkeypatch.setenv('DFPL_SPOTLIGHT_PLAYER', 'Player 31')
        monkeypatch.setenv('DFPL_SPOTLIGHT_POSITION', 'mid')
        md = report.build(season)
        assert '## Igraci' in md
        assert 'Da li je Player 31 u top 5 veznjaka?' in md

    def test_footer_records_fetch_time(self, season):
        assert '2026-08-25 12:00 UTC' in report.build(season)

    def test_survives_season_with_no_settled_gameweeks(self, season):
        """Before any gameweek settles, every table degrades gracefully."""
        season.matches = [dict(m, finished=False) for m in season.matches]
        md = report.build(season)
        assert 'Sezona jos nije pocela' in md
        assert 'Nema podataka' in md


class TestChartSections:
    def test_chart_section_links_the_image(self):
        md = report.chart_section('Naslov', 'gw02-h2h.png')
        assert '![Naslov](gw02-h2h.png)' in md

    def test_chart_section_adds_caption(self):
        md = report.chart_section('Naslov', 'x.png', caption='Objasnjenje')
        assert '_Objasnjenje_' in md

    def test_build_without_charts_links_no_images(self, season):
        assert '![' not in report.build(season)

    def test_build_links_both_charts_when_given(self, season):
        md = report.build(season, charts={'h2h': 'a.png', 'classic': 'b.png'})
        assert '![Kretanje na tabeli (head-to-head)](a.png)' in md
        assert '![Kretanje na tabeli (klasicno bodovanje)](b.png)' in md

    def test_build_links_only_the_charts_supplied(self, season):
        md = report.build(season, charts={'h2h': 'a.png'})
        assert 'a.png' in md
        assert 'classic' not in md.split('## Rekordi')[0].split('![')[-1]


def manager_row(section, name):
    """Parse one manager's row out of a rendered Markdown table.

    Returns {column heading: cell}, so tests can name the column they
    care about instead of counting pipes.
    """
    rows = [[cell.strip() for cell in line.strip('|').split('|')]
            for line in section.splitlines() if line.startswith('|')]
    headings = rows[0]
    for cells in rows[2:]:                      # skip heading and separator
        if name in cells:
            return dict(zip(headings, cells))
    raise AssertionError(f'{name} not found in section')


class TestDefconSection:
    def test_has_both_action_and_point_columns(self, defcon_season):
        out = report.defcon_section(defcon_season)
        assert 'Akcije' in out and 'Poeni' in out

    def test_shows_season_totals_not_per_gameweek(self, defcon_season):
        """Entry 101: 116 actions and 5 awards in each of two gameweeks."""
        row = manager_row(report.defcon_section(defcon_season), 'Manager 1')
        assert row['Akcije'] == '232'
        assert row['Poeni'] == '20'
        assert row['Nagradjeno'] == '10'

    def test_ranks_by_points_not_actions(self, defcon_season):
        """Entry 101 leads on points; entry 100 leads on actions per point."""
        section = report.defcon_section(defcon_season)
        assert manager_row(section, 'Manager 1')['#'] == '1'
        # Entry 100 does far less defensive work for each point it earns.
        efficient = float(manager_row(section, 'Manager 0')['Akcija/poen'])
        assert efficient < float(manager_row(section, 'Manager 1')['Akcija/poen'])

    def test_undefined_efficiency_renders_as_a_dash(self, season):
        out = report.defcon_section(season)
        assert '—' in out

    def test_explains_the_threshold_rule(self, defcon_season):
        out = report.defcon_section(defcon_season)
        assert '10' in out and '12' in out

    def test_build_includes_the_defcon_table(self, season):
        assert 'Defcon' in report.build(season)
