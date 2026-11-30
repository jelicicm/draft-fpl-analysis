from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from draft_fpl_live import app as app_module
from draft_fpl_live.app import create_app, templates
from draft_fpl_live.poller import Poller, State
from draft_fpl_live.scoring import build_scoreboard
from draft_fpl_live.tests.conftest import load_inputs


class FixtureClient:
    """Stands in for fetch.Client, serving the captured gameweeks."""

    def __init__(self):
        self.current = load_inputs(7)

    def game(self):
        return self.current.game

    def bootstrap(self):
        return self.current.bootstrap

    def league(self):
        return self.current.league

    def live(self, gw):
        return load_inputs(gw).live

    def all_picks(self, league, gw):
        return load_inputs(gw).picks


@pytest.fixture
def client():
    poller = Poller(FixtureClient(), State())
    poller.refresh()
    return TestClient(create_app(poller, start_polling=False))


def test_index_renders_current_gameweek(client):
    html = client.get('/').text
    assert 'GW7' in html and 'Echo Athletic' in html
    assert '✓ Isak in for Lewis-Skelly' in html
    assert 'hx-trigger="every 60s"' in html


def test_partial_has_no_page_shell(client):
    html = client.get('/partial/board').text
    assert '<html' not in html and 'id="board"' in html


def test_past_gameweek_is_final_and_static(client):
    html = client.get('/gw/2').text
    assert 'GW2' in html and 'FINAL' in html
    assert 'hx-trigger' not in html
    assert '⇄' in html  # official subs


def test_future_gameweek_is_404(client):
    assert client.get('/gw/8').status_code == 404
    assert client.get('/gw/0').status_code == 404


def test_waiting_page_before_first_poll():
    app = create_app(Poller(FixtureClient(), State()), start_polling=False)
    html = TestClient(app).get('/').text
    assert 'Waiting for FPL data' in html


def test_failed_poll_keeps_last_board():
    poller = Poller(FixtureClient(), State())
    poller.refresh()
    good = poller.state.current
    poller.client.live = lambda gw: (_ for _ in ()).throw(ConnectionError('down'))
    with pytest.raises(ConnectionError):
        poller.refresh()
    assert poller.state.current is good


def test_past_matches_official_league_points():
    """A settled gameweek's scores equal the league's recorded results."""
    for gw in range(1, 7):
        inputs = load_inputs(gw)
        board = build_scoreboard(inputs)
        official = {}
        for m in inputs.league['matches']:
            if m['event'] == gw:
                official[m['league_entry_1']] = m['league_entry_1_points']
                official[m['league_entry_2']] = m['league_entry_2_points']
        ours = {t.league_entry: t.score for m in board.matchups for t in (m.home, m.away)}
        assert ours == official, f'GW{gw}'


@pytest.fixture
def belgrade(monkeypatch):
    """Times render in DFPL_TIMEZONE; pin one with summer/winter time."""
    monkeypatch.setattr(app_module, 'LOCAL_TZ', ZoneInfo('Europe/Belgrade'))


def test_kickoff_times_shown_in_belgrade_time(client, belgrade):
    # TOT-COV kicks off 19:00 UTC; Belgrade is on summer time (UTC+2) then.
    assert 'TOT–COV <span class="dim">Mon 21:00</span>' in client.get('/').text


def test_local_filter_follows_winter_time(belgrade):
    local = templates.env.filters['local']
    assert local(datetime(2026, 10, 24, 19, 0, tzinfo=timezone.utc)) == 'Sat 21:00'  # CEST
    assert local(datetime(2026, 10, 31, 19, 0, tzinfo=timezone.utc)) == 'Sat 20:00'  # CET


class HalfTimeClient(FixtureClient):
    """GW7 as it was at TOT-COV half-time."""

    def __init__(self):
        self.current = load_inputs('7_live')

    def live(self, gw):
        return self.current.live

    def all_picks(self, league, gw):
        return self.current.picks


def test_live_board_shows_playing_and_possible_subs():
    poller = Poller(HalfTimeClient(), State())
    poller.refresh()
    html = TestClient(create_app(poller, start_polling=False)).get('/').text
    assert '21 <small class="maybe">(25)</small>' in html
    assert "? E.Le Fée in for Sávio (Foxtrot Town) if Sávio doesn't come on: 25 pts." in html
    assert '3 playing' in html and '? 1 possible' in html
