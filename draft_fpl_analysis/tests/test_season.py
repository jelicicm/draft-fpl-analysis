"""Season model: identity resolution and gameweek boundaries."""
from draft_fpl_analysis.data import BENCH, STARTERS


class TestIdentity:
    def test_resolves_league_entry_to_entry_id(self, season):
        assert season.entry_from_league_entry(202) == 102

    def test_resolves_index_to_entry_id(self, season):
        assert season.entry_from_idx(3) == 103

    def test_entry_ids_follow_team_idx_order(self, season):
        assert season.entry_ids == [100, 101, 102, 103]

    def test_names_resolve(self, season):
        assert season.name(101) == 'Manager 1'
        assert season.team_name(101) == 'Team 1'


class TestGameweeks:
    def test_played_gws_excludes_unsettled(self, season):
        assert season.played_gws == [1, 2]

    def test_started_but_unfinished_gw_is_excluded(self, season):
        """Auto-subs run only at settlement, so unsettled scores are wrong."""
        season.matches = [dict(m, started=True, finished=False)
                          for m in season.matches]
        assert season.played_gws == []

    def test_current_gw_is_last_settled(self, season):
        assert season.current_gw == 2

    def test_no_settled_matches_means_gw_zero(self, season):
        season.matches = [dict(m, finished=False) for m in season.matches]
        assert season.current_gw == 0
        assert season.played_gws == []


class TestUnsettledGameweeks:
    def test_started_but_unfinished_is_reported_unsettled(self, season):
        season.matches = [dict(m, started=True, finished=False)
                          for m in season.matches]
        assert season.unsettled_gws == [1, 2, 3]

    def test_settled_gameweeks_are_not_unsettled(self, season):
        assert season.unsettled_gws == []

    def test_unstarted_gameweek_is_not_unsettled(self, season):
        """GW3 has not kicked off, so it is pending rather than unsettled."""
        assert 3 not in season.unsettled_gws


class TestAsOf:
    def test_drops_later_gameweeks(self, season):
        snapshot = season.as_of(1)
        assert snapshot.played_gws == [1]
        assert snapshot.current_gw == 1

    def test_keeps_everything_up_to_and_including_the_given_gw(self, season):
        snapshot = season.as_of(2)
        assert snapshot.played_gws == [1, 2]
        assert snapshot.current_gw == 2

    def test_does_not_mutate_the_original(self, season):
        season.as_of(1)
        assert season.played_gws == [1, 2]

    def test_identity_resolution_still_works_on_the_copy(self, season):
        snapshot = season.as_of(1)
        assert snapshot.entry_from_league_entry(202) == 102


class TestSquadAccess:
    def test_starters_are_eleven(self, season):
        assert len(season.squad(100, 1, STARTERS)) == 11

    def test_bench_is_four(self, season):
        assert len(season.squad(100, 1, BENCH)) == 4

    def test_unplayed_gw_is_empty(self, season):
        assert season.squad(100, 10) == []

    def test_stat_lookup_handles_int_and_str_ids(self, season):
        assert season.stat(1, 1, 'total_points') == 2
        assert season.stat('1', 1, 'total_points') == 2

    def test_unknown_player_returns_zero(self, season):
        assert season.stat(9999, 1, 'total_points') == 0

    def test_unknown_stat_returns_zero(self, season):
        assert season.stat(1, 1, 'nonexistent') == 0
