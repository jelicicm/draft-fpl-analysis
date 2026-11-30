"""Analysis functions against a synthetic season with known values."""
from draft_fpl_analysis import analysis
from draft_fpl_analysis.data import BENCH
from draft_fpl_analysis.tests.conftest import make_stats


class TestCompetitionRanks:
    """Standard competition ranking: ties share the lower rank, next skips."""

    def test_ties_share_rank_and_next_skips(self):
        rows = [11, 9, 8, 6, 6, 2]
        ranks = [r for r, _ in analysis.competition_ranks(rows, lambda v: v)]
        assert ranks == [1, 2, 3, 4, 4, 6]

    def test_all_tied_share_first(self):
        ranks = [r for r, _ in analysis.competition_ranks([5, 5, 5], lambda v: v)]
        assert ranks == [1, 1, 1]

    def test_no_ties_is_sequential(self):
        ranks = [r for r, _ in analysis.competition_ranks([3, 2, 1], lambda v: v)]
        assert ranks == [1, 2, 3]

    def test_empty_input(self):
        assert list(analysis.competition_ranks([], lambda v: v)) == []

    def test_three_way_tie_skips_by_three(self):
        rows = [10, 7, 7, 7, 4]
        ranks = [r for r, _ in analysis.competition_ranks(rows, lambda v: v)]
        assert ranks == [1, 2, 2, 2, 5]


class TestScoring:
    def test_starters_score_is_eleven_players(self, season):
        # every player scores 2, so an XI scores 22
        assert analysis.gameweek_points(season, 100, 1) == 22

    def test_bench_score_is_four_players(self, season):
        assert analysis.gameweek_points(season, 100, 1, BENCH) == 8

    def test_bench_totals_sum_played_gws(self, season):
        # 4 bench players x 2 points x 2 played GWs
        totals = analysis.bench_totals(season)
        assert {r['entry_id'] for r in totals} == {100, 101, 102, 103}
        assert all(r['points'] == 16 for r in totals)

    def test_grid_covers_played_gws_only(self, season):
        grid = analysis.score_grid(season)
        assert set(grid) == {100, 101, 102, 103}
        assert set(grid[100]) == {1, 2}


class TestRankings:
    def test_best_scores_sorted_descending(self, season):
        season.players['1']['performance']['1'] = make_stats(total_points=50)
        rows = analysis.ranked_gw_scores(season, n=3, best=True)
        assert rows[0]['points'] >= rows[1]['points'] >= rows[2]['points']
        assert rows[0]['entry_id'] == 100  # team 0 owns player 1

    def test_worst_scores_sorted_ascending(self, season):
        season.players['1']['performance']['1'] = make_stats(total_points=-5)
        rows = analysis.ranked_gw_scores(season, n=3, best=False)
        assert rows[0]['points'] <= rows[1]['points']

    def test_n_limits_results(self, season):
        assert len(analysis.ranked_gw_scores(season, n=3)) == 3

    def test_extremes_report_all_tied_managers(self, season):
        # all teams score 22 in GW1, so every one of them ties for best
        best_gw1 = analysis.extremes_by_gameweek(season, best=True)[0]
        assert best_gw1['gw'] == 1
        assert len(best_gw1['entry_ids']) == 4

    def test_extreme_counts_include_zero_scorers(self, season):
        season.players['1']['performance']['1'] = make_stats(total_points=50)
        season.players['1']['performance']['2'] = make_stats(total_points=50)
        counts = {r['entry_id']: r['count'] for r in analysis.extreme_gw_counts(season)}
        assert set(counts) == {100, 101, 102, 103}
        assert counts[100] == 2


class TestH2HAndClassic:
    def test_h2h_awards_three_for_win_one_for_draw(self, season):
        rows = {r['entry_id']: r for r in analysis.h2h_table(season)}
        assert rows[100]['won'] == 1 and rows[100]['lost'] == 1
        assert rows[100]['h2h_points'] == 3
        assert rows[103]['drawn'] == 1
        assert rows[103]['h2h_points'] == 1

    def test_h2h_ignores_unsettled_matches(self, season):
        assert all(r['played'] == 2 for r in analysis.h2h_table(season))

    def test_h2h_tracks_points_for_and_against(self, season):
        rows = {r['entry_id']: r for r in analysis.h2h_table(season)}
        assert rows[100]['points_for'] == 45   # 30 + 15
        assert rows[100]['points_against'] == 60  # 20 + 40

    def test_classic_ranks_by_total_points(self, season):
        season.players['1']['performance']['1'] = make_stats(total_points=99)
        table = analysis.classic_table(season)
        assert table[0]['entry_id'] == 100
        assert table[0]['position'] == 1

    def test_delta_is_classic_minus_h2h(self, season):
        for row in analysis.classic_vs_h2h(season):
            assert row['delta'] == row['classic_position'] - row['h2h_position']

    def test_every_manager_appears_once(self, season):
        rows = analysis.classic_vs_h2h(season)
        assert sorted(r['entry_id'] for r in rows) == [100, 101, 102, 103]

    def test_streak_counts_latest_run_and_skips_unsettled(self, season):
        # GW3 (unsettled) would otherwise extend 103's losing run
        assert analysis.current_streaks(season) == {
            100: (1, 'L'), 101: (1, 'W'), 102: (1, 'W'), 103: (1, 'L')}
        season.matches[-1].update(finished=True, league_entry_1_points=50,
                                  league_entry_2_points=10)
        streaks = analysis.current_streaks(season)
        assert streaks[103] == (2, 'L') and streaks[100] == (1, 'W')

    def test_streak_none_without_settled_matches(self, season):
        season.matches = [dict(m, finished=False) for m in season.matches]
        assert set(analysis.current_streaks(season).values()) == {None}


class TestSubstitutions:
    def test_benefit_is_in_minus_out(self, season):
        season.subs = {1: {100: [{'in': 1, 'out': 12}]}}
        season.players['1']['performance']['1'] = make_stats(total_points=9)
        season.players['12']['performance']['1'] = make_stats(total_points=2)
        rows = analysis.substitution_benefits(season)
        assert rows[0]['benefit'] == 7

    def test_unsettled_gw_subs_ignored(self, season):
        season.subs = {3: {100: [{'in': 1, 'out': 12}]}}
        assert analysis.substitution_benefits(season) == []

    def test_totals_cover_every_manager(self, season):
        season.subs = {1: {100: [{'in': 1, 'out': 12}]}}
        totals = analysis.substitution_totals(season)
        assert len(totals) == 4


class TestSquadStats:
    def test_line_totals_split_by_position(self, season):
        stats = analysis.points_by_line(season)[100]
        assert sum(stats[line]['total'] for line in ('GK', 'DEF', 'MID', 'FWD')) == 44

    def test_average_is_total_over_appearances(self, season):
        stats = analysis.points_by_line(season)[100]
        for line in ('GK', 'DEF', 'MID', 'FWD'):
            if stats[line]['count']:
                assert stats[line]['average'] == round(
                    stats[line]['total'] / stats[line]['count'], 2)

    def test_stat_totals_sum_tracked_key(self, season):
        for gw in ('1', '2'):
            season.players['1']['performance'][gw] = make_stats(yellow_cards=1)
        totals = {r['entry_id']: r['value']
                  for r in analysis.squad_stat_totals(season, 'yellow_cards')}
        assert totals[100] == 2

    def test_position_filter_restricts_to_line(self, season):
        # player 1 is a GK, player 20 a DEF; only the GK should count
        for gw in ('1', '2'):
            season.players['1']['performance'][gw] = make_stats(clean_sheets=1)
            season.players['20']['performance'][gw] = make_stats(clean_sheets=1)
        totals = {r['entry_id']: r['value'] for r in analysis.squad_stat_totals(
            season, 'clean_sheets', positions=('GK',))}
        assert totals[100] == 2


class TestPlayerSpotlight:
    def test_leaders_limited_by_rank_not_row_count(self, season):
        result = analysis.player_rank_spotlight(season, 'Player 31', 'FWD', top_n=5)
        assert all(r['rank'] <= 5 for r in result['leaders'])
        assert all(r['position'] == 'FWD' for r in result['leaders'])

    def test_ties_at_the_cut_are_all_included(self, season):
        """A "top 5" must show everyone ranked 5th or better."""
        from draft_fpl_analysis.tests.conftest import make_stats
        # ranks 1,2,3,4,4,4 -> six players all rank <= 5
        for pid, pts in ((31, 20), (32, 15), (33, 12), (34, 9), (35, 9), (36, 9)):
            season.players[str(pid)]['performance']['1'] = make_stats(total_points=pts)
        result = analysis.player_rank_spotlight(season, 'Player 31', 'FWD', top_n=5)
        assert len(result['leaders']) == 6
        assert [r['rank'] for r in result['leaders']] == [1, 2, 3, 4, 4, 4]

    def test_rank_beyond_cut_is_excluded(self, season):
        from draft_fpl_analysis.tests.conftest import make_stats
        for pid, pts in ((31, 20), (32, 15), (33, 12), (34, 9), (35, 9), (36, 9)):
            season.players[str(pid)]['performance']['1'] = make_stats(total_points=pts)
        result = analysis.player_rank_spotlight(season, 'Player 31', 'FWD', top_n=3)
        assert [r['rank'] for r in result['leaders']] == [1, 2, 3]

    def test_spotlight_flagged_when_inside_top(self, season):
        season.players['31']['performance']['1'] = make_stats(total_points=500)
        result = analysis.player_rank_spotlight(season, 'Player 31', 'FWD', top_n=5)
        assert result['in_top'] is True
        assert result['spotlight']['rank'] == 1

    def test_spotlight_carries_true_rank_when_outside(self, season):
        for pid in range(31, 40):
            season.players[str(pid)]['performance']['1'] = make_stats(total_points=500)
        result = analysis.player_rank_spotlight(season, 'Player 40', 'FWD', top_n=5)
        assert result['in_top'] is False
        assert result['spotlight']['rank'] > 5

    def test_missing_player_returns_none(self, season):
        result = analysis.player_rank_spotlight(season, 'Nobody At All', 'FWD')
        assert result['spotlight'] is None


class TestRankingApplied:
    """1224 ranking must reach the values other code consumes."""

    def test_classic_positions_tie(self, season):
        # every team fields 11 players worth 2 points -> all tied on total
        table = analysis.classic_table(season)
        assert [r['position'] for r in table] == [1, 1, 1, 1]

    def test_h2h_ties_need_both_sort_keys(self, season):
        rows = analysis.h2h_table(season)
        for row in rows:
            same = [r for r in rows
                    if (r['h2h_points'], r['points_for'])
                    == (row['h2h_points'], row['points_for'])]
            assert len({r['position'] for r in same}) == 1

    def test_spotlight_ranks_tie(self, season):
        from draft_fpl_analysis.tests.conftest import make_stats
        # two forwards tied on 6, one ahead on 11
        season.players['31']['performance']['1'] = make_stats(total_points=11)
        season.players['32']['performance']['1'] = make_stats(total_points=6)
        season.players['33']['performance']['1'] = make_stats(total_points=6)
        result = analysis.player_rank_spotlight(season, 'Player 31', 'FWD', top_n=5)
        ranks = [r['rank'] for r in result['leaders']]
        assert ranks[0] == 1
        assert ranks[1] == ranks[2] == 2   # the tied pair shares rank 2
        assert ranks[3] == 4               # next rank skips past both

    def test_consistency_rank_ties(self, season):
        stats = analysis.team_score_statistics(season)
        # identical squads -> identical std_dev -> all rank 1
        assert {s['consistency_rank'] for s in stats.values()} == {1}


class TestPositionHistory:
    """Cumulative standings after each settled gameweek."""

    def test_covers_every_manager_and_played_gw(self, season):
        history = analysis.position_history(season)
        assert set(history) == set(season.entry_ids)
        for by_gw in history.values():
            assert sorted(by_gw) == season.played_gws

    def test_excludes_unsettled_gameweeks(self, season):
        """GW3 is started-but-unsettled in the fixture and must not appear."""
        history = analysis.position_history(season)
        assert all(3 not in by_gw for by_gw in history.values())

    def test_positions_are_cumulative_not_per_gameweek(self, season):
        """GW2 standings must reflect GW1+GW2, not GW2 alone."""
        history = analysis.position_history(season)
        gw2 = {e: by_gw[2] for e, by_gw in history.items()}
        table = {r['entry_id']: r['position'] for r in analysis.h2h_table(season)}
        assert gw2 == table

    def test_ties_share_a_position(self, season):
        """1224: two managers level after GW1 share the same number."""
        history = analysis.position_history(season, analysis.classic_table)
        gw1 = sorted(by_gw[1] for by_gw in history.values())
        # every position is the 1-based index of its first occurrence
        for offset, position in enumerate(gw1, 1):
            assert position <= offset

    def test_classic_and_h2h_can_differ(self, season):
        h2h = analysis.position_history(season, analysis.h2h_table)
        classic = analysis.position_history(season, analysis.classic_table)
        assert set(h2h) == set(classic)


class TestTablesUpto:
    def test_h2h_upto_first_gw_counts_one_match_each(self, season):
        for row in analysis.h2h_table(season, upto=1):
            assert row['played'] == 1

    def test_classic_upto_is_a_prefix_sum(self, season):
        grid = analysis.score_grid(season)
        for row in analysis.classic_table(season, upto=1):
            assert row['total'] == grid[row['entry_id']][1]

    def test_upto_none_matches_full_season(self, season):
        assert analysis.h2h_table(season, upto=None) == analysis.h2h_table(season)
        assert analysis.classic_table(season, upto=None) == analysis.classic_table(season)


class TestDefconPoints:
    """The per-match threshold rule, in isolation."""

    def test_defender_scores_at_ten(self):
        assert analysis.defcon_points(10, 'DEF') == 2

    def test_defender_scores_nothing_at_nine(self):
        assert analysis.defcon_points(9, 'DEF') == 0

    def test_midfielder_needs_twelve(self):
        assert analysis.defcon_points(11, 'MID') == 0
        assert analysis.defcon_points(12, 'MID') == 2

    def test_forward_uses_the_midfield_threshold(self):
        assert analysis.defcon_points(12, 'FWD') == 2

    def test_keepers_never_score_defcon(self):
        assert analysis.defcon_points(99, 'GK') == 0

    def test_unknown_position_scores_nothing(self):
        assert analysis.defcon_points(99, 'UNK') == 0

    def test_points_do_not_stack_above_the_threshold(self):
        """Twice the actions is still one award, not two."""
        assert analysis.defcon_points(20, 'DEF') == 2


class TestDefconReturns:
    def test_covers_every_manager(self, season):
        rows = analysis.defcon_returns(season)
        assert {r['entry_id'] for r in rows} == set(season.entry_ids)

    def test_sorted_by_points_descending(self, defcon_season):
        rows = analysis.defcon_returns(defcon_season)
        points = [r['points'] for r in rows]
        assert points == sorted(points, reverse=True)

    def test_counts_actions_and_the_points_they_earned(self, defcon_season):
        """Entry 100 fields one qualifying starter, entry 101 fields five."""
        rows = {r['entry_id']: r for r in analysis.defcon_returns(defcon_season)}
        settled = len(defcon_season.played_gws)
        assert rows[100]['points'] == 1 * analysis.DEFCON_POINTS * settled
        assert rows[101]['points'] == 5 * analysis.DEFCON_POINTS * settled

    def test_below_threshold_actions_are_counted_but_score_nothing(
            self, defcon_season):
        """The whole point: volume without concentration is worthless.

        Entry 101 racks up 116 actions a gameweek to entry 100's 10, but
        six of its eleven starters sit one action short of the threshold
        and contribute nothing but bulk.
        """
        rows = {r['entry_id']: r for r in analysis.defcon_returns(defcon_season)}
        settled = len(defcon_season.played_gws)
        assert rows[100]['actions'] == 10 * settled
        assert rows[101]['actions'] == 116 * settled
        # Eleven times the actions, five times the points: far less efficient.
        assert rows[101]['actions'] > rows[100]['actions']
        assert rows[101]['per_point'] > rows[100]['per_point']

    def test_no_points_leaves_efficiency_undefined(self, season):
        """The plain fixture has no defensive actions at all."""
        for row in analysis.defcon_returns(season):
            assert row['points'] == 0
            assert row['per_point'] is None

    def test_per_point_divides_actions_by_points(self, defcon_season):
        for row in analysis.defcon_returns(defcon_season):
            if row['points']:
                assert row['per_point'] == round(
                    row['actions'] / row['points'], 1)

    def test_returns_counts_rewarded_appearances(self, defcon_season):
        for row in analysis.defcon_returns(defcon_season):
            assert row['points'] == row['returns'] * analysis.DEFCON_POINTS

    def test_ignores_unsettled_gameweeks(self, defcon_season):
        """GW3 has identical data but is unplayed, so it must not count.

        Every gameweek in the fixture is the same, so counting three
        instead of two would inflate every total by exactly half.
        """
        rows = {r['entry_id']: r
                for r in analysis.defcon_returns(defcon_season)}
        settled = len(defcon_season.played_gws)
        assert settled == 2
        per_gw = analysis.defcon_returns(defcon_season)
        assert all(r['returns'] % settled == 0 for r in per_gw)
        # Entry 100 fields exactly one qualifying starter per gameweek.
        assert rows[100]['returns'] == 1 * settled
