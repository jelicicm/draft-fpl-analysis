"""Synthetic season fixtures.

Tests run against constructed data rather than the live cache so they
stay valid across seasons and refetches.
"""
import numpy as np
import pytest

from draft_fpl_analysis.api import TRACKED_STATS
from draft_fpl_analysis.analysis import DEFCON_THRESHOLDS
from draft_fpl_analysis.data import Season

NUM_TEAMS = 4
NUM_GWS = 38


def make_stats(**overrides):
    stats = {key: 0 for key in TRACKED_STATS}
    stats.update(overrides)
    return stats


@pytest.fixture
def managers():
    return {
        100 + i: {
            'league_entry': 200 + i,
            'team_idx': i,
            'name': f'Manager {i}',
            'team': f'Team {i}',
            'short_name': f'M{i}',
        }
        for i in range(NUM_TEAMS)
    }


@pytest.fixture
def players():
    """40 players: ids 1-40, ten per line, each worth a fixed 2 points a GW."""
    lines = ['GK'] * 10 + ['DEF'] * 10 + ['MID'] * 10 + ['FWD'] * 10
    return {
        str(pid): {
            'name': f'Player {pid}',
            'web_name': f'P{pid}',
            'position': lines[pid - 1],
            'performance': {
                str(gw): make_stats(total_points=2, minutes=90)
                for gw in range(1, NUM_GWS + 1)
            },
        }
        for pid in range(1, 41)
    }


@pytest.fixture
def rosters():
    """Each team holds 15 distinct players; team i owns ids 15i+1 .. 15i+15."""
    rosters = np.zeros((NUM_TEAMS, NUM_GWS, 15), dtype=int)
    for team_idx in range(NUM_TEAMS):
        squad = [(team_idx * 15 + slot) % 40 + 1 for slot in range(15)]
        for gw in range(2):  # only GW1 and GW2 populated
            rosters[team_idx, gw, :] = squad
    return rosters


@pytest.fixture
def matches():
    """Two settled gameweeks of h2h fixtures, plus one unsettled."""
    return [
        {'event': 1, 'finished': True, 'started': True,
         'league_entry_1': 200, 'league_entry_1_points': 30,
         'league_entry_2': 201, 'league_entry_2_points': 20,
         'winning_league_entry': 200, 'winning_method': 'p'},
        {'event': 1, 'finished': True, 'started': True,
         'league_entry_1': 202, 'league_entry_1_points': 25,
         'league_entry_2': 203, 'league_entry_2_points': 25,
         'winning_league_entry': None, 'winning_method': None},
        {'event': 2, 'finished': True, 'started': True,
         'league_entry_1': 200, 'league_entry_1_points': 15,
         'league_entry_2': 202, 'league_entry_2_points': 40,
         'winning_league_entry': 202, 'winning_method': 'p'},
        {'event': 2, 'finished': True, 'started': True,
         'league_entry_1': 201, 'league_entry_1_points': 35,
         'league_entry_2': 203, 'league_entry_2_points': 10,
         'winning_league_entry': 201, 'winning_method': 'p'},
        {'event': 3, 'finished': False, 'started': False,
         'league_entry_1': 200, 'league_entry_1_points': 0,
         'league_entry_2': 203, 'league_entry_2_points': 0,
         'winning_league_entry': None, 'winning_method': None},
    ]


@pytest.fixture
def season(managers, rosters, players, matches):
    return Season(
        managers=managers,
        rosters=rosters,
        players=players,
        subs={},
        matches=matches,
        standings=[],
        fetched_at='2026-08-25 12:00 UTC',
    )


@pytest.fixture
def defcon_players():
    """Players whose defensive actions sit deliberately either side of the
    threshold, so the scoring rule is actually exercised.

    Team 1 starts five defenders and six midfielders (see `rosters`), so
    it is the team with a full outfield XI to score with. Odd-numbered
    players clear their threshold exactly; even-numbered ones fall one
    short, so every team fields a mix and the rule has to be applied per
    player rather than per squad.
    """
    lines = ['GK'] * 10 + ['DEF'] * 10 + ['MID'] * 10 + ['FWD'] * 10
    players = {}
    for pid in range(1, 41):
        position = lines[pid - 1]
        threshold = DEFCON_THRESHOLDS.get(position)
        if threshold is None:
            actions = 0                  # keepers are ineligible
        elif pid % 2:
            actions = threshold          # exactly enough to score
        else:
            actions = threshold - 1      # one short, worth nothing
        players[str(pid)] = {
            'name': f'Player {pid}',
            'web_name': f'P{pid}',
            'position': position,
            'performance': {
                str(gw): make_stats(total_points=2, minutes=90,
                                    defensive_contribution=actions)
                for gw in range(1, NUM_GWS + 1)
            },
        }
    return players


@pytest.fixture
def defcon_season(managers, rosters, defcon_players, matches):
    return Season(
        managers=managers,
        rosters=rosters,
        players=defcon_players,
        subs={},
        matches=matches,
        standings=[],
        fetched_at='2026-08-25 12:00 UTC',
    )
