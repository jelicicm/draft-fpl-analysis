from dataclasses import replace

import pytest

from draft_fpl_live.scoring import (
    Status,
    autosubs,
    build_scoreboard,
    formation_limits,
    provisional_bonus,
)
from draft_fpl_live.tests.conftest import element_id, load_inputs

LIMITS = {'GK': (1, 1), 'DEF': (3, 5), 'MID': (2, 5), 'FWD': (1, 3)}

# A 4-4-2 squad: ids 1-11 start, 12-15 bench (GK, DEF, MID, FWD).
POS_442 = ['GK'] + ['DEF'] * 4 + ['MID'] * 4 + ['FWD'] * 2 + ['GK', 'DEF', 'MID', 'FWD']


def squad(overrides=None, positions=POS_442):
    """Everyone played unless overridden: {id: 'out' | 'pending'}."""
    overrides = overrides or {}
    status = {}
    for i, pos in enumerate(positions, start=1):
        kind = overrides.get(i, 'played')
        status[i] = Status(pos=pos, played=kind == 'played', done=kind != 'pending')
    return list(range(1, 16)), status


def team(board, name):
    return next(t for m in board.matchups for t in (m.home, m.away) if t.name == name)


# --- auto-subs: constructed cases ---------------------------------------

def test_no_subs_when_everyone_played():
    ids, status = squad()
    xi, subs = autosubs(ids, status, LIMITS)
    assert xi == ids[:11] and subs == []


def test_keeper_only_replaced_by_keeper():
    ids, status = squad({1: 'out'})
    xi, subs = autosubs(ids, status, LIMITS)
    assert [(s.out, s.in_) for s in subs] == [(1, 12)]


def test_outfield_starter_skips_bench_keeper():
    ids, status = squad({2: 'out'})
    _, subs = autosubs(ids, status, LIMITS)
    assert [(s.out, s.in_) for s in subs] == [(2, 13)]


def test_formation_minimum_blocks_sub():
    # 3-5-2 with a DEF out: the bench MID and FWD ahead would leave 2 DEF,
    # so the bench DEF in last place comes in.
    positions = ['GK'] + ['DEF'] * 3 + ['MID'] * 5 + ['FWD'] * 2 + ['GK', 'MID', 'FWD', 'DEF']
    ids, status = squad({2: 'out'}, positions)
    _, subs = autosubs(ids, status, LIMITS)
    assert [(s.out, s.in_) for s in subs] == [(2, 15)]


def test_formation_maximum_blocks_sub():
    # 5-4-1 with a MID out: the bench DEF (13) would make 6 DEF.
    positions = ['GK'] + ['DEF'] * 5 + ['MID'] * 4 + ['FWD'] + ['GK', 'DEF', 'FWD', 'MID']
    ids, status = squad({7: 'out'}, positions)
    _, subs = autosubs(ids, status, LIMITS)
    assert [(s.out, s.in_) for s in subs] == [(7, 14)]


def test_pending_starter_is_not_subbed():
    ids, status = squad({5: 'pending'})
    _, subs = autosubs(ids, status, LIMITS)
    assert subs == []


def test_out_bench_player_never_comes_on():
    ids, status = squad({3: 'out', 13: 'out'})
    _, subs = autosubs(ids, status, LIMITS)
    assert [(s.out, s.in_) for s in subs] == [(3, 14)]


def test_each_bench_player_used_once():
    ids, status = squad({6: 'out', 7: 'out'})
    _, subs = autosubs(ids, status, LIMITS)
    assert [(s.out, s.in_) for s in subs] == [(6, 13), (7, 14)]


def test_sub_locked_when_nothing_pending():
    ids, status = squad({4: 'out'})
    _, subs = autosubs(ids, status, LIMITS)
    assert subs[0].locked and subs[0].blockers == ()


def test_pending_bench_player_ahead_is_a_blocker():
    ids, status = squad({4: 'out', 13: 'pending'})
    _, subs = autosubs(ids, status, LIMITS)
    assert [(s.out, s.in_) for s in subs] == [(4, 14)]
    assert subs[0].blockers == (13,) and not subs[0].locked


def test_pending_bench_keeper_does_not_block_outfield_sub():
    ids, status = squad({4: 'out', 12: 'pending'})
    _, subs = autosubs(ids, status, LIMITS)
    assert subs[0].locked


def test_pending_earlier_starter_is_a_blocker():
    # If 2 ends up not playing he is processed first and takes 13.
    ids, status = squad({2: 'pending', 5: 'out'})
    _, subs = autosubs(ids, status, LIMITS)
    assert [(s.out, s.in_) for s in subs] == [(5, 13)]
    assert subs[0].blockers == (2,)


def test_formation_limits_read_from_settings(gw7):
    assert formation_limits(gw7.bootstrap) == LIMITS


# --- provisional bonus ---------------------------------------------------

def bps_fixture(values):
    return {'stats': [{'s': 'bonus', 'h': [], 'a': []},
                      {'s': 'bps', 'h': [{'element': e, 'value': v} for e, v in values], 'a': []}]}


@pytest.mark.parametrize('values, expected', [
    ([(1, 30), (2, 20), (3, 10), (4, 5)], {1: 3, 2: 2, 3: 1}),
    ([(1, 30), (2, 30), (3, 10), (4, 5)], {1: 3, 2: 3, 3: 1}),
    ([(1, 30), (2, 20), (3, 20), (4, 5)], {1: 3, 2: 2, 3: 2}),
    ([(1, 30), (2, 30), (3, 30), (4, 5)], {1: 3, 2: 3, 3: 3}),
    ([(1, 30), (2, 20), (3, 10), (4, 10)], {1: 3, 2: 2, 3: 1, 4: 1}),
])
def test_provisional_bonus_ties(values, expected):
    assert provisional_bonus(bps_fixture(values)) == expected


def test_no_provisional_bonus_once_confirmed():
    fixture = bps_fixture([(1, 30)])
    fixture['stats'][0]['h'] = [{'element': 1, 'value': 3}]
    assert provisional_bonus(fixture) == {}


# --- real data -----------------------------------------------------------

def test_gw7_bruno_gets_locked_isak_sub(gw7):
    board = build_scoreboard(gw7)
    bruno = team(board, 'We talk about Bruno')
    assert bruno.score == 50
    assert [(s.out_name, s.in_name, s.status) for s in bruno.subs] == [
        ('Lewis-Skelly', 'Isak', 'locked')]
    assert bruno.score_without_unsure == 50
    assert [p.name for p in bruno.subbed_out] == ['Lewis-Skelly']


def test_gw7_scores_never_below_starting_xi(gw7):
    board = build_scoreboard(gw7)
    for m in board.matchups:
        for t in (m.home, m.away):
            assert t.score >= sum(p.points for p in t.starters if p.sub != 'in')


def test_gw7_breakdown_sums_to_points(gw7):
    board = build_scoreboard(gw7)
    for m in board.matchups:
        for t in (m.home, m.away):
            for p in t.starters + t.bench + t.subbed_out:
                assert sum(r.points for r in p.breakdown) == p.points, p.name


def test_gw7_solanke_waiting_for_monday(gw7):
    board = build_scoreboard(gw7)
    solanke = next(p for p in team(board, 'We talk about Bruno').starters if p.name == 'Solanke')
    assert solanke.state == 'waiting' and solanke.kickoff is not None
    assert team(board, 'We talk about Bruno').to_play == 1
    assert team(board, 'We talk about Bruno').playing == 0


def test_gw7_fixture_strip_and_table(gw7):
    board = build_scoreboard(gw7)
    assert len(board.fixtures) == 10
    assert board.fixtures[0].state == 'upcoming'  # nothing live; TOT-COV next
    assert len(board.table) == 8
    assert [r.rank for r in board.table] == list(range(1, 9))


def undo_subs(picks_response, element_type):
    """Past squads come back post-sub; rebuild the order the manager set.

    Swapping each sub back restores the bench order, but the game keeps
    the XI sorted GK, DEF, MID, FWD, which loses the order of starters
    within a position. The API lists subs in processing order, so
    subbed-out starters are placed in that order within their position.
    """
    slot = {p['element']: p['position'] for p in picks_response['picks']}
    for sub in reversed(picks_response['subs']):
        a, b = sub['element_in'], sub['element_out']
        slot[a], slot[b] = slot[b], slot[a]
    order = sorted(slot, key=lambda e: slot[e])
    sub_rank = {s['element_out']: i for i, s in enumerate(picks_response['subs'])}
    xi = sorted(order[:11], key=lambda e: (element_type[e], sub_rank.get(e, -1), slot[e]))
    picks = [{'element': e, 'position': pos} for pos, e in enumerate(xi + order[11:], start=1)]
    return {**picks_response, 'picks': picks, 'subs': []}


@pytest.mark.parametrize('gw', range(1, 7))
def test_autosubs_match_real_game_history(gw):
    """Undo the game's real subs, re-run ours, expect the same subs."""
    inputs = load_inputs(gw)
    real = {entry: sorted((s['element_out'], s['element_in']) for s in resp['subs'])
            for entry, resp in inputs.picks.items()}
    element_type = {e['id']: e['element_type'] for e in inputs.bootstrap['elements']}
    presub = replace(inputs, picks={e: undo_subs(r, element_type) for e, r in inputs.picks.items()})

    board = build_scoreboard(presub, final=False)
    for m in board.matchups:
        for t in (m.home, m.away):
            ours = sorted((s.out, s.in_) for s in t.subs)
            assert ours == real[t.entry_id], f'GW{gw} {t.name}'


# --- mid-match snapshot (TOT-COV at half-time, 2026-10-19) ----------------

def test_live_fixture_minute_comes_from_players():
    """The API leaves fixture 'minutes' at 0 while a match is in play."""
    board = build_scoreboard(load_inputs('7_live'))
    live = [f for f in board.fixtures if f.state == 'live']
    assert [(f.home, f.away, f.minutes) for f in live] == [('TOT', 'COV', 45)]
    assert board.any_live


def test_live_player_is_marked_and_still_to_play():
    board = build_scoreboard(load_inputs('7_live'))
    bruno = team(board, 'We talk about Bruno')
    solanke = next(p for p in bruno.starters if p.name == 'Solanke')
    assert solanke.state == 'live' and solanke.minutes == 45
    assert (bruno.playing, bruno.to_play) == (1, 0)


def test_starter_live_on_zero_minutes_gives_possible_sub():
    """Sávio started for Stigo but sat on the real bench at half-time."""
    board = build_scoreboard(load_inputs('7_live'))
    stigo = team(board, 'Stigo Zdravko Tzolis')
    assert stigo.subs == []  # he can still come on, so nothing is projected yet
    assert [(s.out_name, s.in_name, s.status) for s in stigo.possible_subs] == [
        ('Sávio', 'E.Le Fée', 'possible')]
    assert (stigo.score, stigo.score_if_benched) == (21, 25)
    assert (stigo.playing, stigo.to_play) == (3, 0)


def test_no_possible_subs_without_live_zero_minute_players():
    board = build_scoreboard(load_inputs('7_live'))
    bruno = team(board, 'We talk about Bruno')
    assert bruno.possible_subs == [] and bruno.score_if_benched is None


def test_possible_subs_only_while_live(gw7):
    for m in build_scoreboard(gw7).matchups + build_scoreboard(load_inputs(6)).matchups:
        for t in (m.home, m.away):
            assert t.possible_subs == [] and t.score_if_benched is None
