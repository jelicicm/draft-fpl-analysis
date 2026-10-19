"""API response parsing. No network: payloads are stubbed."""
import pytest

from draft_fpl_analysis import api


@pytest.fixture
def game_payload():
    """The shape /api/game returns -- about 150 bytes on the wire."""
    return {
        'current_event': 1,
        'current_event_finished': False,
        'next_event': 2,
        'processing_status': 'n',
        'trades_time_for_approval': True,
        'waivers_processed': False,
    }


class TestGameStatus:
    def test_reads_current_gw_and_finished(self, monkeypatch, game_payload):
        monkeypatch.setattr(api, '_get', lambda url: game_payload)
        status = api.fetch_game_status()
        assert status['current_gw'] == 1
        assert status['finished'] is False
        assert status['next_gw'] == 2

    def test_settled_gameweek(self, monkeypatch, game_payload):
        game_payload['current_event_finished'] = True
        game_payload['waivers_processed'] = True
        monkeypatch.setattr(api, '_get', lambda url: game_payload)
        status = api.fetch_game_status()
        assert status['finished'] is True
        assert status['waivers_processed'] is True

    def test_uses_the_small_game_endpoint(self, monkeypatch, game_payload):
        """Settlement checks must not hit a heavyweight endpoint."""
        seen = []

        def record(url):
            seen.append(url)
            return game_payload

        monkeypatch.setattr(api, '_get', record)
        api.fetch_game_status()
        assert seen == ['https://draft.premierleague.com/api/game']

    def test_missing_waivers_field_defaults_false(self, monkeypatch, game_payload):
        del game_payload['waivers_processed']
        monkeypatch.setattr(api, '_get', lambda url: game_payload)
        assert api.fetch_game_status()['waivers_processed'] is False


class TestTrackedStats:
    def test_defensive_contribution_is_tracked(self):
        assert 'defensive_contribution' in api.TRACKED_STATS

    def test_discipline_stats_tracked(self):
        for stat in ('yellow_cards', 'red_cards', 'clean_sheets', 'minutes'):
            assert stat in api.TRACKED_STATS
