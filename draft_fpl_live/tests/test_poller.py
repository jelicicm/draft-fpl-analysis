from datetime import datetime, timedelta, timezone

from draft_fpl_live.poller import ACTIVE_SECONDS, IDLE_SECONDS, MAX_SLEEP, Poller, State, next_interval
from draft_fpl_live.tests.test_app import FixtureClient

NOW = datetime(2026, 10, 24, 15, 0, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)


def fixture(kickoff, state):
    return {
        'kickoff_time': kickoff.strftime('%Y-%m-%dT%H:%M:%SZ') if kickoff else None,
        'started': state in ('live', 'finished'),
        'finished_provisional': state == 'finished',
    }


def test_live_match_polls_actively():
    assert next_interval([fixture(NOW - HOUR, 'live')], NOW) == ACTIVE_SECONDS


def test_stays_active_two_hours_after_final_whistle():
    # Kicked off 3h ago: ended ~1h05 ago, still inside the bonus window.
    assert next_interval([fixture(NOW - 3 * HOUR, 'finished')], NOW) == ACTIVE_SECONDS


def test_sleeps_once_bonus_window_has_passed():
    fixtures = [fixture(NOW - 5 * HOUR, 'finished'), fixture(NOW + 2 * HOUR, 'upcoming')]
    assert next_interval(fixtures, NOW) == (2 * HOUR - timedelta(minutes=5)).total_seconds()


def test_wakes_five_minutes_before_kickoff():
    fixtures = [fixture(NOW + timedelta(minutes=3), 'upcoming')]
    assert next_interval(fixtures, NOW) == ACTIVE_SECONDS


def test_late_start_keeps_polling():
    fixtures = [fixture(NOW - timedelta(minutes=10), 'upcoming')]
    assert next_interval(fixtures, NOW) == ACTIVE_SECONDS


def test_long_sleep_is_capped():
    fixtures = [fixture(NOW + 4 * 24 * HOUR, 'upcoming')]
    assert next_interval(fixtures, NOW) == MAX_SLEEP.total_seconds()


def test_postponed_fixture_does_not_keep_poller_awake():
    # Kickoff long past but never started, and one with no date at all.
    fixtures = [fixture(NOW - 6 * HOUR, 'upcoming'), fixture(None, 'upcoming')]
    assert next_interval(fixtures, NOW) == IDLE_SECONDS


def test_nothing_scheduled_is_idle():
    assert next_interval([], NOW) == IDLE_SECONDS


# --- squads are refetched once the deadline passes -------------------------

class EarlyFlipClient(FixtureClient):
    """GW7 data, but the game reports GW7 as current before its deadline."""

    DEADLINE = datetime(2026, 10, 17, 10, 0, tzinfo=timezone.utc)

    def __init__(self):
        super().__init__()
        self.picks_calls = 0

    def bootstrap(self):
        events = {'data': [{'id': 7, 'deadline_time': '2026-10-17T10:00:00Z'}]}
        return {**self.current.bootstrap, 'events': events}

    def game(self):
        return {**self.current.game, 'current_event_finished': False}

    def all_picks(self, league, gw):
        self.picks_calls += 1
        return super().all_picks(league, gw)


def test_squads_fetched_before_deadline_are_fetched_again_after_it():
    client = EarlyFlipClient()
    now = [client.DEADLINE - 3 * 24 * HOUR]
    poller = Poller(client, State(), clock=lambda: now[0])

    poller.refresh()
    poller.refresh()
    assert client.picks_calls == 1  # cached while waivers are still open

    now[0] = client.DEADLINE + timedelta(minutes=1)
    poller.refresh()
    poller.refresh()
    assert client.picks_calls == 2  # once more, now that squads are locked


def test_missing_deadline_counts_as_passed():
    client = FixtureClient()  # trimmed bootstrap has no 'events'
    poller = Poller(client, State())
    poller.refresh()
    gw, locked, _ = poller._gw_cache_key
    assert (gw, locked) == (7, True)
