"""Background polling: keeps State.current fresh, computes past GWs on demand.

League and squads are fetched once per (gameweek, deadline passed,
finished): squads lock at the deadline and only change again when the
gameweek is processed and real subs are applied. Keying on the deadline
means squads fetched early (if `current_event` moves on before the
deadline) are fetched again once they are locked. Bootstrap (names, formation rules,
upcoming kickoff times) is refreshed every MAX_SLEEP. Otherwise each
poll is two small requests: `game` and `live`.
"""
import asyncio
import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from draft_fpl_live.scoring import Inputs, build_scoreboard, fixture_state, parse_time

log = logging.getLogger(__name__)

ACTIVE_SECONDS = 180
IDLE_SECONDS = 1800

MATCH_LENGTH = timedelta(minutes=115)  # kickoff to final whistle, half-time included
BONUS_WINDOW = timedelta(hours=2)      # bonus is usually confirmed within this after FT
WAKE_BEFORE = timedelta(minutes=5)
# Longest sleep between polls. Bounds how late we notice the gameweek
# being processed, or a kickoff moved earlier.
MAX_SLEEP = timedelta(hours=6)


def next_interval(fixtures, now):
    """Seconds until the next poll.

    fixtures: this GW's and next GW's fixture dicts ('started',
              'finished_provisional', 'kickoff_time' as ISO 8601 UTC)
    now:      timezone-aware datetime

    Active (every ACTIVE_SECONDS) from WAKE_BEFORE a kickoff until
    BONUS_WINDOW after the estimated final whistle. Otherwise sleep until
    WAKE_BEFORE the next kickoff, capped at MAX_SLEEP.
    """
    wake_at = []
    for f in fixtures:
        kickoff = parse_time(f['kickoff_time'])
        if kickoff is None:  # postponed, no date yet
            continue
        state = fixture_state(f)
        if state == 'live':
            return ACTIVE_SECONDS
        if state == 'finished' and now < kickoff + MATCH_LENGTH + BONUS_WINDOW:
            return ACTIVE_SECONDS
        if state == 'upcoming':
            if kickoff - WAKE_BEFORE <= now < kickoff + MATCH_LENGTH:
                return ACTIVE_SECONDS  # about to start, or starting late
            if now < kickoff:
                wake_at.append(kickoff - WAKE_BEFORE)

    if not wake_at:
        return IDLE_SECONDS
    return max(1, min((min(wake_at) - now).total_seconds(), MAX_SLEEP.total_seconds()))


@dataclass
class State:
    current: Optional[object] = None          # Scoreboard
    current_gw: Optional[int] = None
    updated_at: Optional[datetime] = None
    last_error: Optional[str] = None
    past: dict = field(default_factory=dict)  # gw -> Scoreboard, never changes


def deadline(bootstrap, gw):
    """The gameweek's deadline, or None if bootstrap doesn't list it."""
    events = bootstrap.get('events', {}).get('data', [])
    return next((parse_time(e['deadline_time']) for e in events if e['id'] == gw), None)


class Poller:
    def __init__(self, client, state, clock=lambda: datetime.now(timezone.utc)):
        self.client = client
        self.clock = clock
        self.state = state
        self._gw_cache_key = None
        self._gw_cache = None   # (league, picks)
        self._bootstrap = None
        self._bootstrap_at = None
        self._fixtures = []
        self._lock = threading.Lock()

    def _bootstrap_data(self):
        now = self.clock()
        if self._bootstrap is None or now - self._bootstrap_at >= MAX_SLEEP:
            self._bootstrap = self.client.bootstrap()
            self._bootstrap_at = now
        return self._bootstrap

    def _per_gameweek(self, game):
        bootstrap = self._bootstrap_data()
        gw = game['current_event']
        locks_at = deadline(bootstrap, gw)
        locked = locks_at is None or self.clock() >= locks_at
        key = (gw, locked, game['current_event_finished'])
        if key != self._gw_cache_key:
            league = self.client.league()
            picks = self.client.all_picks(league, gw)
            self._gw_cache = (league, picks)
            self._gw_cache_key = key
            log.info('Loaded squads for GW%s (deadline passed=%s, finished=%s)', *key)
        return (bootstrap, *self._gw_cache)

    def refresh(self):
        """One poll. Raises on any failure; State keeps the last good board."""
        game = self.client.game()
        bootstrap, league, picks = self._per_gameweek(game)
        gw = game['current_event']
        live = self.client.live(gw)

        board = build_scoreboard(Inputs(gw, game, bootstrap, league, live, picks))
        next_gw = bootstrap.get('fixtures', {}).get(str(gw + 1), [])
        self._fixtures = live['fixtures'] + next_gw
        self.state.current = board
        self.state.current_gw = gw
        self.state.updated_at = self.clock()
        self.state.last_error = None

    def past(self, gw):
        """Scoreboard for a gameweek before the current one (cached forever)."""
        if gw in self.state.past:
            return self.state.past[gw]
        with self._lock:
            if gw not in self.state.past:
                game = self.client.game()
                bootstrap, league, _ = self._per_gameweek(game)
                inputs = Inputs(gw, game, bootstrap, league, self.client.live(gw),
                                self.client.all_picks(league, gw))
                self.state.past[gw] = build_scoreboard(inputs)
        return self.state.past[gw]

    async def run(self):
        while True:
            try:
                await asyncio.to_thread(self.refresh)
                delay = next_interval(self._fixtures, self.clock())
            except Exception as exc:  # never let one bad poll kill the loop
                log.exception('Poll failed')
                self.state.last_error = f'{type(exc).__name__}: {exc}'
                delay = ACTIVE_SECONDS  # retry soon rather than sleeping hours
            log.info('Next poll in %d s', delay)
            await asyncio.sleep(delay)


def is_stale(state, now, limit=timedelta(minutes=10)):
    """Data older than `limit` while matches are in play."""
    board = state.current
    if board is None or state.updated_at is None:
        return False
    return board.any_live and now - state.updated_at > limit

