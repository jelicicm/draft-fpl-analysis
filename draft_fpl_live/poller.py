"""Background polling: keeps State.current fresh, computes past GWs on demand.

Per-gameweek data (bootstrap, league, squads) is fetched once per
(gameweek, finished) pair, since squads lock at the deadline and only
change again when the gameweek is processed and real subs are applied.
After that, each poll is two small requests: `game` and `live`.
"""
import asyncio
import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from draft_fpl_live.scoring import Inputs, build_scoreboard, fixture_state

log = logging.getLogger(__name__)

ACTIVE_SECONDS = 180
IDLE_SECONDS = 1800


def next_interval(fixtures, now):
    """Seconds until the next poll, given this GW's live fixtures.

    fixtures: the live feed's fixture dicts ('started', 'finished_provisional',
              'kickoff_time' as ISO 8601 UTC)
    now:      timezone-aware datetime

    TODO(you): decide when the poller counts as "active". Return
    ACTIVE_SECONDS or IDLE_SECONDS (or anything in between).
    fixture_state(f) gives 'upcoming' | 'live' | 'finished'.
    """
    return ACTIVE_SECONDS


@dataclass
class State:
    current: Optional[object] = None          # Scoreboard
    current_gw: Optional[int] = None
    updated_at: Optional[datetime] = None
    last_error: Optional[str] = None
    past: dict = field(default_factory=dict)  # gw -> Scoreboard, never changes


class Poller:
    def __init__(self, client, state):
        self.client = client
        self.state = state
        self._gw_cache_key = None
        self._gw_cache = None   # (game, bootstrap, league, picks)
        self._fixtures = []
        self._lock = threading.Lock()

    def _per_gameweek(self, game):
        key = (game['current_event'], game['current_event_finished'])
        if key != self._gw_cache_key:
            gw = game['current_event']
            bootstrap = self.client.bootstrap()
            league = self.client.league()
            picks = self.client.all_picks(league, gw)
            self._gw_cache = (bootstrap, league, picks)
            self._gw_cache_key = key
            log.info('Loaded squads for GW%s (finished=%s)', *key)
        return self._gw_cache

    def refresh(self):
        """One poll. Raises on any failure; State keeps the last good board."""
        game = self.client.game()
        bootstrap, league, picks = self._per_gameweek(game)
        gw = game['current_event']
        live = self.client.live(gw)

        board = build_scoreboard(Inputs(gw, game, bootstrap, league, live, picks))
        self._fixtures = live['fixtures']
        self.state.current = board
        self.state.current_gw = gw
        self.state.updated_at = datetime.now(timezone.utc)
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
            except Exception as exc:  # never let one bad poll kill the loop
                log.exception('Poll failed')
                self.state.last_error = f'{type(exc).__name__}: {exc}'
            delay = next_interval(self._fixtures, datetime.now(timezone.utc))
            await asyncio.sleep(delay)


def is_stale(state, now, limit=timedelta(minutes=10)):
    """Data older than `limit` while matches are in play."""
    board = state.current
    if board is None or state.updated_at is None:
        return False
    return board.any_live and now - state.updated_at > limit

