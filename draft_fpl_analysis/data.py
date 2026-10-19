"""The Season object: everything the analysis layer needs, assembled once.

Reads exclusively from cache. Nothing here touches the network -- run
`dfpl --fetch` to refresh what this loads.
"""
from dataclasses import dataclass, field, replace

import numpy as np

from draft_fpl_analysis import fileops

STARTERS = (0, 11)
BENCH = (11, 15)
SQUAD = (0, 15)

LINES = ('GK', 'DEF', 'MID', 'FWD')


class MissingCacheError(RuntimeError):
    """Raised when analysis is attempted before any data has been fetched."""


@dataclass
class Season:
    managers: dict          # entry_id -> {league_entry, team_idx, name, team, short_name}
    rosters: np.ndarray     # (teams, 38, 15) of player ids, post-substitution
    players: dict           # player_id -> {name, position, performance: {gw: {stat: v}}}
    subs: dict              # gw -> entry_id -> [{in, out}]
    matches: list           # h2h fixtures with points and winner
    standings: list         # official league table rows
    fetched_at: str
    _by_league_entry: dict = field(default_factory=dict, repr=False)
    _by_idx: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        self._by_league_entry = {m['league_entry']: eid for eid, m in self.managers.items()}
        self._by_idx = {m['team_idx']: eid for eid, m in self.managers.items()}

    # -- identity resolution -------------------------------------------------

    def entry_from_league_entry(self, league_entry):
        return self._by_league_entry[league_entry]

    def entry_from_idx(self, team_idx):
        return self._by_idx[team_idx]

    def idx(self, entry_id):
        return self.managers[entry_id]['team_idx']

    def name(self, entry_id):
        return self.managers[entry_id]['name']

    def team_name(self, entry_id):
        return self.managers[entry_id]['team']

    @property
    def entry_ids(self):
        """Entry ids in stable team_idx order."""
        return [self._by_idx[i] for i in sorted(self._by_idx)]

    @property
    def num_teams(self):
        return len(self.managers)

    # -- gameweek helpers ----------------------------------------------------

    @property
    def played_gws(self):
        """Gameweeks the API has settled.

        Must be `finished`, not `started`: automatic substitutions only run
        at settlement, so an unsettled gameweek scores non-playing starters
        as 0 instead of the bench player who replaced them. Those totals are
        wrong, not merely provisional.
        """
        return sorted({m['event'] for m in self.matches if m['finished']})

    @property
    def current_gw(self):
        played = self.played_gws
        return played[-1] if played else 0

    @property
    def unsettled_gws(self):
        """Gameweeks kicked off but not yet settled by the API.

        Their scores are incomplete until automatic substitutions run, so
        they are deliberately excluded from every stat.
        """
        settled = set(self.played_gws)
        return sorted({m['event'] for m in self.matches
                       if m['started'] and m['event'] not in settled})

    # -- player stat access --------------------------------------------------

    def player(self, player_id):
        return self.players.get(str(player_id))

    def stat(self, player_id, gw, key='total_points'):
        """One stat for one player in one gameweek. 0 when unknown."""
        player = self.player(player_id)
        if not player:
            return 0
        return player['performance'].get(str(gw), {}).get(key, 0)

    def position(self, player_id):
        player = self.player(player_id)
        return player['position'] if player else 'UNK'

    def player_name(self, player_id):
        player = self.player(player_id)
        return player['name'] if player else f'Unknown ({player_id})'

    def squad(self, entry_id, gw, lineup=SQUAD):
        """Player ids for a manager in a gameweek, for the given slice."""
        row = self.rosters[self.idx(entry_id), gw - 1, slice(*lineup)]
        return [int(pid) for pid in row if pid > 0]

    def as_of(self, gw):
        """A copy of this season as it stood after gameweek `gw`.

        Drops every match from later gameweeks, which is enough on its
        own: `current_gw`, `played_gws` and `unsettled_gws` are all
        derived from `matches`, and every analysis/report/chart function
        reads gameweeks through those or through direct per-gw lookups
        (`stat`, `squad`), never by scanning ahead. `standings` is left
        untouched since nothing in the report reads it.
        """
        return replace(self, matches=[m for m in self.matches if m['event'] <= gw])


def load(season=fileops.CURRENT_SEASON):
    """Assemble the Season from cached files."""
    if not fileops.cache_exists(season):
        raise MissingCacheError(
            f'No cached data for season {season}. Run `dfpl --fetch` first.'
        )

    details = fileops.load_league_details(season)
    managers = {int(k): v for k, v in fileops.load_managers(season).items()}

    return Season(
        managers=managers,
        rosters=fileops.load_rosters(season),
        players=fileops.load_player_info(season),
        subs={int(gw): teams for gw, teams in (fileops.load_subs(season) or {}).items()},
        matches=details['matches'],
        standings=details['standings'],
        fetched_at=fileops.load_fetch_time(season),
    )
