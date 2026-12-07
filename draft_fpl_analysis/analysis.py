"""Pure analysis: Season in, plain data structures out.

No printing, no file access, no network. Every function is safe to call
mid-season -- gameweeks the API has not settled are simply absent.
"""
from collections import Counter, defaultdict

import numpy as np

from draft_fpl_analysis.data import BENCH, LINES, SQUAD, STARTERS

WIN_POINTS = 3
DRAW_POINTS = 1


def competition_ranks(rows, key):
    """Yield (rank, row) using standard competition ranking ("1224").

    Rows must already be sorted. Tied rows share the lower rank and the
    next distinct value skips ahead, so ranks always line up with
    position in the list.
    """
    rank = 0
    previous = object()
    for offset, row in enumerate(rows, 1):
        value = key(row)
        if value != previous:
            rank = offset
            previous = value
        yield rank, row


# -- scoring -----------------------------------------------------------------

def gameweek_points(season, entry_id, gw, lineup=STARTERS):
    """Points for one manager in one gameweek.

    Roster positions are post-substitution, so slots 0-10 are the players
    who actually counted and 11-14 are the bench that stayed unused.
    """
    return sum(season.stat(pid, gw, 'total_points')
               for pid in season.squad(entry_id, gw, lineup))


def score_grid(season, lineup=STARTERS):
    """{entry_id: {gw: points}} across every settled gameweek."""
    return {
        entry_id: {gw: gameweek_points(season, entry_id, gw, lineup)
                   for gw in season.played_gws}
        for entry_id in season.entry_ids
    }


def _flatten(grid):
    return [(entry_id, gw, points)
            for entry_id, by_gw in grid.items()
            for gw, points in by_gw.items()]


def ranked_gw_scores(season, n=15, best=True, lineup=STARTERS):
    """The n highest (or lowest) individual team-gameweek scores."""
    rows = _flatten(score_grid(season, lineup))
    rows.sort(key=lambda r: (-r[2], r[1]) if best else (r[2], r[1]))
    return [{'entry_id': e, 'gw': gw, 'points': p} for e, gw, p in rows[:n]]


def extremes_by_gameweek(season, best=True):
    """The best (or worst) score in each settled gameweek, by GW order.

    Ties return every manager who shares the extreme score.
    """
    grid = score_grid(season)
    results = []
    for gw in season.played_gws:
        scores = {entry_id: by_gw[gw] for entry_id, by_gw in grid.items()}
        target = max(scores.values()) if best else min(scores.values())
        results.append({
            'gw': gw,
            'points': target,
            'entry_ids': [e for e, p in scores.items() if p == target],
        })
    return results


def extreme_gw_counts(season, best=True):
    """How many times each manager owned the best (or worst) score of a GW."""
    counts = Counter()
    for row in extremes_by_gameweek(season, best):
        counts.update(row['entry_ids'])
    for entry_id in season.entry_ids:
        counts.setdefault(entry_id, 0)
    return sorted(
        ({'entry_id': e, 'count': c} for e, c in counts.items()),
        key=lambda r: (-r['count'], r['entry_id']),
    )


def team_score_statistics(season, lineup=STARTERS):
    """Total, average, median, spread and consistency rank per manager."""
    grid = score_grid(season)
    stats = {}
    for entry_id, by_gw in grid.items():
        scores = np.array(list(by_gw.values()), dtype=float)
        if scores.size == 0:
            continue
        mean = float(np.mean(scores))
        std = float(np.std(scores))
        stats[entry_id] = {
            'total': int(scores.sum()),
            'avg': round(mean, 2),
            'median': round(float(np.median(scores)), 2),
            'min': int(scores.min()),
            'max': int(scores.max()),
            'std_dev': round(std, 2),
            'coefficient_of_variation': round((std / mean) * 100, 2) if mean else 0.0,
        }

    ordered = sorted(stats, key=lambda e: stats[e]['std_dev'])
    for rank, entry_id in competition_ranks(ordered, lambda e: stats[e]['std_dev']):
        stats[entry_id]['consistency_rank'] = rank
    return stats


# -- head-to-head vs classic -------------------------------------------------

def h2h_table(season, upto=None):
    """Reconstruct the h2h league table from settled matches.

    `upto` bounds the table to gameweeks <= that number, giving the
    standings as they were after that gameweek. None means the whole
    season so far.
    """
    rows = {entry_id: {'entry_id': entry_id, 'played': 0, 'won': 0, 'drawn': 0,
                       'lost': 0, 'points_for': 0, 'points_against': 0, 'h2h_points': 0}
            for entry_id in season.entry_ids}

    for match in season.matches:
        if not match['finished']:
            continue
        if upto is not None and match['event'] > upto:
            continue
        home = season.entry_from_league_entry(match['league_entry_1'])
        away = season.entry_from_league_entry(match['league_entry_2'])
        home_pts = match['league_entry_1_points']
        away_pts = match['league_entry_2_points']

        for entry_id, scored, conceded in ((home, home_pts, away_pts),
                                           (away, away_pts, home_pts)):
            row = rows[entry_id]
            row['played'] += 1
            row['points_for'] += scored
            row['points_against'] += conceded
            if scored > conceded:
                row['won'] += 1
                row['h2h_points'] += WIN_POINTS
            elif scored == conceded:
                row['drawn'] += 1
                row['h2h_points'] += DRAW_POINTS
            else:
                row['lost'] += 1

    ranked = sorted(rows.values(),
                    key=lambda r: (-r['h2h_points'], -r['points_for']))
    for position, row in competition_ranks(
            ranked, lambda r: (r['h2h_points'], r['points_for'])):
        row['position'] = position
    return ranked


def pairwise_h2h(season):
    """Total points each pair of managers scored against each other.

    Maps (a, b) -> {'points': [a_pts, b_pts], 'record': [won, drawn, lost]}
    summed over all settled meetings, with a before b in
    `season.entry_ids` order and the record from a's side. Pairs that
    never met are absent.
    """
    order = {e: i for i, e in enumerate(season.entry_ids)}
    totals = {}
    for match in season.matches:
        if not match['finished']:
            continue
        a = season.entry_from_league_entry(match['league_entry_1'])
        b = season.entry_from_league_entry(match['league_entry_2'])
        a_pts = match['league_entry_1_points']
        b_pts = match['league_entry_2_points']
        if order[a] > order[b]:
            a, b, a_pts, b_pts = b, a, b_pts, a_pts
        pair = totals.setdefault((a, b), {'points': [0, 0], 'record': [0, 0, 0]})
        pair['points'][0] += a_pts
        pair['points'][1] += b_pts
        pair['record'][0 if a_pts > b_pts else 1 if a_pts == b_pts else 2] += 1
    return totals


def current_streaks(season):
    """{entry_id: (count, 'W'|'D'|'L')} for each manager's running h2h streak.

    Managers with no settled match map to None.
    """
    results = {entry_id: [] for entry_id in season.entry_ids}
    for match in sorted((m for m in season.matches if m['finished']),
                        key=lambda m: m['event']):
        home = season.entry_from_league_entry(match['league_entry_1'])
        away = season.entry_from_league_entry(match['league_entry_2'])
        home_pts = match['league_entry_1_points']
        away_pts = match['league_entry_2_points']
        for entry_id, scored, conceded in ((home, home_pts, away_pts),
                                           (away, away_pts, home_pts)):
            results[entry_id].append(
                'W' if scored > conceded else 'D' if scored == conceded else 'L')

    streaks = {}
    for entry_id, history in results.items():
        if not history:
            streaks[entry_id] = None
            continue
        last = history[-1]
        count = 0
        for outcome in reversed(history):
            if outcome != last:
                break
            count += 1
        streaks[entry_id] = (count, last)
    return streaks


def classic_table(season, upto=None):
    """Rank managers purely by total points scored, as classic FPL would.

    `upto` bounds the total to gameweeks <= that number, giving the
    table as it stood after that gameweek.
    """
    totals = [{'entry_id': entry_id,
               'total': sum(points for gw, points in by_gw.items()
                            if upto is None or gw <= upto)}
              for entry_id, by_gw in score_grid(season).items()]
    totals.sort(key=lambda r: -r['total'])
    for position, row in competition_ranks(totals, lambda r: r['total']):
        row['position'] = position
    return totals


def classic_vs_h2h(season):
    """Both tables side by side, with the position each manager gained or lost.

    A positive delta means head-to-head treated them better than raw
    scoring would have.
    """
    h2h = {row['entry_id']: row for row in h2h_table(season)}
    classic = {row['entry_id']: row for row in classic_table(season)}
    streaks = current_streaks(season)

    combined = []
    for entry_id, h2h_row in h2h.items():
        classic_row = classic[entry_id]
        combined.append({
            'entry_id': entry_id,
            'h2h_position': h2h_row['position'],
            'classic_position': classic_row['position'],
            'delta': classic_row['position'] - h2h_row['position'],
            'record': f"{h2h_row['won']}-{h2h_row['drawn']}-{h2h_row['lost']}",
            'h2h_points': h2h_row['h2h_points'],
            'total_points': classic_row['total'],
            'streak': streaks[entry_id],
        })
    combined.sort(key=lambda r: r['h2h_position'])
    return combined


# -- bench and substitutions -------------------------------------------------

def substitution_benefits(season):
    """Points rescued by automatic substitutions, per manager per gameweek.

    Rosters already reflect the swap, so this is the counterfactual: what
    the auto-sub earned compared with leaving the absent player in.
    """
    benefits = []
    for gw, teams in season.subs.items():
        if gw not in season.played_gws:
            continue
        for entry_id, sub_list in teams.items():
            entry_id = int(entry_id)
            gained = sum(season.stat(sub['in'], gw, 'total_points')
                         - season.stat(sub['out'], gw, 'total_points')
                         for sub in sub_list)
            benefits.append({'entry_id': entry_id, 'gw': gw, 'benefit': gained})

    benefits.sort(key=lambda r: (-r['benefit'], r['gw']))
    return benefits


def substitution_totals(season):
    """Season-long total of auto-sub gains per manager."""
    totals = {entry_id: 0 for entry_id in season.entry_ids}
    for row in substitution_benefits(season):
        totals[row['entry_id']] += row['benefit']
    return sorted(
        ({'entry_id': e, 'benefit': b} for e, b in totals.items()),
        key=lambda r: -r['benefit'],
    )


def points_left_on_bench(season, n=15):
    """Highest bench scores -- points that never made it into the XI."""
    return ranked_gw_scores(season, n=n, best=True, lineup=BENCH)


def bench_totals(season):
    """Season-long points left on the bench per manager, most first."""
    return sorted(
        ({'entry_id': e, 'points': sum(by_gw.values())}
         for e, by_gw in score_grid(season, BENCH).items()),
        key=lambda r: (-r['points'], r['entry_id']),
    )


# -- squad composition -------------------------------------------------------

def points_by_line(season, lineup=STARTERS):
    """Total and per-appearance average points by squad line, per manager."""
    stats = {
        entry_id: {line: {'total': 0, 'count': 0, 'average': 0.0} for line in LINES}
        for entry_id in season.entry_ids
    }

    for entry_id in season.entry_ids:
        for gw in season.played_gws:
            for pid in season.squad(entry_id, gw, lineup):
                line = season.position(pid)
                if line not in stats[entry_id]:
                    continue
                stats[entry_id][line]['total'] += season.stat(pid, gw, 'total_points')
                stats[entry_id][line]['count'] += 1

        for line in LINES:
            bucket = stats[entry_id][line]
            if bucket['count']:
                bucket['average'] = round(bucket['total'] / bucket['count'], 2)

    return stats


def squad_stat_totals(season, stat_key, lineup=STARTERS, positions=None):
    """Sum any tracked stat over the players each manager fielded.

    Parameterised rather than duplicated so cards, defcon and clean
    sheets all share one code path. `positions` restricts the count to
    certain lines -- e.g. ('GK',) for goalkeeper clean sheets.
    """
    totals = {entry_id: 0 for entry_id in season.entry_ids}
    for entry_id in season.entry_ids:
        for gw in season.played_gws:
            for pid in season.squad(entry_id, gw, lineup):
                if positions and season.position(pid) not in positions:
                    continue
                totals[entry_id] += season.stat(pid, gw, stat_key)
    return sorted(
        ({'entry_id': e, 'value': v} for e, v in totals.items()),
        key=lambda r: -r['value'],
    )


# -- individual footballers --------------------------------------------------

def player_totals(season, stat_key='total_points', position=None):
    """Season totals for every footballer, optionally filtered to one line."""
    totals = []
    for pid, player in season.players.items():
        if position and player['position'] != position:
            continue
        total = sum(gw_stats.get(stat_key, 0)
                    for gw_stats in player['performance'].values())
        totals.append({'player_id': int(pid), 'name': player['name'],
                       'position': player['position'], 'value': total})
    totals.sort(key=lambda r: -r['value'])
    return totals


def player_rank_spotlight(season, player_name, position, top_n=5):
    """Top scorers in a line, plus one named player if they fall outside.

    Leaders are everyone ranked `top_n` or better, not the first `top_n`
    rows -- with tied ranks those differ, and a "top 5" that stopped after
    five rows could hide players who genuinely placed 5th.
    """
    ranked = player_totals(season, 'total_points', position)
    for rank, row in competition_ranks(ranked, lambda r: r['value']):
        row['rank'] = rank

    leaders = [row for row in ranked if row['rank'] <= top_n]
    spotlight = next(
        (row for row in ranked if player_name.lower() in row['name'].lower()),
        None,
    )
    in_top = spotlight is not None and spotlight['rank'] <= top_n
    return {'leaders': leaders, 'spotlight': spotlight, 'in_top': in_top}


# -- position history --------------------------------------------------------

def position_history(season, table_fn=h2h_table):
    """{entry_id: {gw: position}} after each settled gameweek.

    Rebuilds the whole table at every gameweek rather than tracking
    positions incrementally, so ties resolve by the same "1224" rule the
    final table uses -- managers level on points genuinely share a
    position instead of being split by arrival order.

    `table_fn` picks the ranking system: `h2h_table` for the real league,
    `classic_table` for the imaginary total-points one. Both accept the
    same `upto` bound, so this works unchanged for either.
    """
    history = {entry_id: {} for entry_id in season.entry_ids}
    for gw in season.played_gws:
        for row in table_fn(season, upto=gw):
            history[row['entry_id']][gw] = row['position']
    return history


# -- defensive contribution --------------------------------------------------

# FPL awards 2 points for hitting a defensive-action threshold in a single
# match: 10 for defenders, 12 for midfielders and forwards. Goalkeepers are
# not eligible at all.
DEFCON_POINTS = 2
DEFCON_THRESHOLDS = {'DEF': 10, 'MID': 12, 'FWD': 12}


def defcon_points(actions, position):
    """Points earned by one player's defensive actions in one match.

    The threshold is per match, so this must never be handed a season
    total -- a defender with nine actions in each of two games has
    eighteen actions and no points at all.
    """
    threshold = DEFCON_THRESHOLDS.get(position)
    if threshold is None:
        return 0
    return DEFCON_POINTS if actions >= threshold else 0


def defcon_returns(season, lineup=STARTERS):
    """Defensive actions and the points they actually earned, per manager.

    The raw action count answers "how much defensive work did my squad
    do"; the points answer "how much of it paid". They diverge sharply,
    because actions below the threshold score nothing however many a
    player piles up.
    """
    rows = {entry_id: {'actions': 0, 'points': 0, 'returns': 0}
            for entry_id in season.entry_ids}

    for entry_id in season.entry_ids:
        bucket = rows[entry_id]
        for gw in season.played_gws:
            for pid in season.squad(entry_id, gw, lineup):
                actions = season.stat(pid, gw, 'defensive_contribution')
                bucket['actions'] += actions
                earned = defcon_points(actions, season.position(pid))
                bucket['points'] += earned
                if earned:
                    bucket['returns'] += 1

    for entry_id, bucket in rows.items():
        bucket['entry_id'] = entry_id
        # Actions spent per point earned: lower is more efficient. None
        # rather than zero when nothing was earned, so the report can say
        # so plainly instead of implying perfect efficiency.
        bucket['per_point'] = (round(bucket['actions'] / bucket['points'], 1)
                               if bucket['points'] else None)

    return sorted(rows.values(), key=lambda r: (-r['points'], -r['actions']))
