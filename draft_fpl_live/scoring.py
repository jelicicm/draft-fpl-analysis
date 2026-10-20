"""Turn raw Draft FPL responses into a Scoreboard. Pure: no I/O.

Everything here takes the API's dicts as they arrive and returns plain
dataclasses for the templates. The rules are documented in
docs/superpowers/specs/2026-10-19-live-scoreboard-design.md.
"""
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Optional

POSITIONS = {1: 'GK', 2: 'DEF', 3: 'MID', 4: 'FWD'}
SQUAD_KEYS = {'GK': 'GKP', 'DEF': 'DEF', 'MID': 'MID', 'FWD': 'FWD'}
STARTERS = 11
H2H_POINTS = {'win': 3, 'draw': 1, 'loss': 0}


# --- inputs --------------------------------------------------------------

@dataclass(frozen=True)
class Inputs:
    """Everything needed to score one gameweek."""
    gw: int
    game: dict
    bootstrap: dict
    league: dict
    live: dict
    picks: dict  # entry_id -> entry/{id}/event/{gw} response

    @classmethod
    def from_dict(cls, d):
        picks = {int(k): v for k, v in d['picks'].items()}
        return cls(d['gw'], d['game'], d['bootstrap'], d['league'], d['live'], picks)

    @property
    def final(self):
        """Squads are post-sub and every score is settled."""
        current = self.game['current_event']
        return self.gw < current or (self.gw == current and self.game['current_event_finished'])


# --- output --------------------------------------------------------------

@dataclass
class BreakdownRow:
    label: str
    points: int
    provisional: bool = False


@dataclass
class PlayerLine:
    id: int
    name: str
    pos: str
    opponents: str          # "vs ARS" / "@ ars" / "vs ARS, @ che"
    state: str              # live | played | waiting | out
    minutes: int
    points: int
    breakdown: list
    kickoff: Optional[datetime]
    sub: Optional[str] = None         # in | out
    sub_status: Optional[str] = None  # locked | may_change | official


@dataclass
class SubLine:
    out: int
    in_: int
    out_name: str
    in_name: str
    status: str                   # locked | may_change | official | possible
    blockers: list = field(default_factory=list)  # names


@dataclass
class TeamScore:
    entry_id: int
    league_entry: int
    name: str
    manager: str
    starters: list      # PlayerLine, scoring XI in squad order
    subbed_out: list
    bench: list
    subs: list          # SubLine
    score: int
    score_without_unsure: int
    playing: int        # XI players whose match is in progress
    to_play: int        # XI players whose match hasn't kicked off
    possible_subs: list = field(default_factory=list)  # SubLine, if live 0' players stay off
    score_if_benched: Optional[int] = None  # score with possible_subs, when it differs


@dataclass
class Matchup:
    home: TeamScore
    away: TeamScore


@dataclass
class FixtureLine:
    id: int
    home: str
    away: str
    home_score: Optional[int]
    away_score: Optional[int]
    state: str              # live | upcoming | finished
    minutes: int
    kickoff: Optional[datetime]


@dataclass
class TableRow:
    rank: int
    name: str
    points: int
    scored: int
    move: int               # positions gained this gameweek (negative = dropped)


@dataclass
class Scoreboard:
    gw: int
    final: bool
    matchups: list
    fixtures: list
    table: list

    @property
    def any_live(self):
        return any(f.state == 'live' for f in self.fixtures)


# --- per-player state ----------------------------------------------------

@dataclass(frozen=True)
class Status:
    """What auto-subs need to know about one player."""
    pos: str
    played: bool   # minutes > 0
    done: bool     # every fixture finished (or he has none)

    @property
    def out(self):
        return not self.played and self.done

    @property
    def pending(self):
        return not self.played and not self.done


def fixture_state(fixture):
    if fixture['finished_provisional']:
        return 'finished'
    return 'live' if fixture['started'] else 'upcoming'


def parse_time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def formation_limits(bootstrap):
    squad = bootstrap['settings']['squad']
    return {pos: (squad[f'min_play_{key}'], squad[f'max_play_{key}'])
            for pos, key in SQUAD_KEYS.items()}


def provisional_bonus(fixture):
    """{element: bonus} from BPS, or {} once the game has confirmed bonus.

    Top three BPS get 3, 2, 1. Tied players share the higher award and
    the next award is skipped, so ties give 3,3,1 / 3,2,2 / 3,3,3.
    """
    stats = {s['s']: s['h'] + s['a'] for s in fixture['stats']}
    if stats.get('bonus') or not stats.get('bps'):
        return {}

    ranked = sorted(stats['bps'], key=lambda e: -e['value'])
    bonus = {}
    for rank, entry in enumerate(ranked):
        if rank > 0 and entry['value'] == ranked[rank - 1]['value']:
            bonus[entry['element']] = bonus[ranked[rank - 1]['element']]
        elif rank < 3:
            bonus[entry['element']] = 3 - rank
        else:
            break
    return bonus


def _breakdown_label(item):
    if item['stat'] == 'minutes':
        return f"Minutes played ({item['value']}′)"
    if item['value'] > 1:
        return f"{item['name']} ×{item['value']}"
    return item['name']


class _Players:
    """Builds a PlayerLine and a Status for any element id."""

    def __init__(self, inputs):
        self.elements = {e['id']: e for e in inputs.bootstrap['elements']}
        self.teams = {t['id']: t['short_name'] for t in inputs.bootstrap['teams']}
        self.live = {int(k): v for k, v in inputs.live['elements'].items()}
        self.fixtures = {f['id']: f for f in inputs.live['fixtures']}
        self.by_team = {}
        for f in inputs.live['fixtures']:
            self.by_team.setdefault(f['team_h'], []).append(f)
            self.by_team.setdefault(f['team_a'], []).append(f)
        self.bonus = {
            fid: provisional_bonus(f) for fid, f in self.fixtures.items()
            if fixture_state(f) != 'upcoming'
        }

    def _fixtures_of(self, element_id):
        return self.by_team.get(self.elements[element_id]['team'], [])

    def _stats(self, element_id):
        data = self.live.get(element_id)
        return (data['stats'], data['explain']) if data else ({'minutes': 0, 'total_points': 0}, [])

    def status(self, element_id):
        stats, _ = self._stats(element_id)
        fixtures = self._fixtures_of(element_id)
        return Status(
            pos=POSITIONS[self.elements[element_id]['element_type']],
            played=stats['minutes'] > 0,
            done=all(fixture_state(f) == 'finished' for f in fixtures),
        )

    def line(self, element_id):
        element = self.elements[element_id]
        stats, explain = self._stats(element_id)
        fixtures = self._fixtures_of(element_id)
        multi = len(fixtures) > 1

        breakdown = []
        for items, fixture_id in explain:
            prefix = f'{self._opponent(element, self.fixtures[fixture_id])}: ' if multi else ''
            breakdown += [BreakdownRow(prefix + _breakdown_label(i), i['points'])
                          for i in items if i['points']]
        for f in fixtures:
            extra = self.bonus.get(f['id'], {}).get(element_id, 0)
            if extra:
                breakdown.append(BreakdownRow('Bonus', extra, provisional=True))

        status = self.status(element_id)
        states = [fixture_state(f) for f in fixtures]
        if 'live' in states:
            state = 'live'
        elif status.played:
            state = 'played'
        elif status.pending:
            state = 'waiting'
        else:
            state = 'out'

        upcoming = [f for f in fixtures if fixture_state(f) == 'upcoming']
        return PlayerLine(
            id=element_id,
            name=element['web_name'],
            pos=status.pos,
            opponents=', '.join(self._opponent(element, f) for f in fixtures),
            state=state,
            minutes=stats['minutes'],
            points=sum(r.points for r in breakdown),
            breakdown=breakdown,
            kickoff=parse_time(upcoming[0]['kickoff_time']) if upcoming else None,
        )

    def _opponent(self, element, fixture):
        if fixture['team_h'] == element['team']:
            return f"vs {self.teams[fixture['team_a']]}"
        return f"@ {self.teams[fixture['team_h']]}"


# --- auto-subs -----------------------------------------------------------

@dataclass(frozen=True)
class Sub:
    out: int
    in_: int
    blockers: tuple = ()  # pending players who could still change this sub

    @property
    def locked(self):
        return not self.blockers


def _valid(xi, status, limits):
    counts = {pos: 0 for pos in limits}
    for element_id in xi:
        counts[status[element_id].pos] += 1
    return all(lo <= counts[pos] <= hi for pos, (lo, hi) in limits.items())


def _swap(xi, index, element_id):
    return xi[:index] + [element_id] + xi[index + 1:]


def autosubs(squad, status, limits):
    """Project auto-subs: (scoring XI, [Sub]).

    squad:  15 element ids in squad order (0-10 start, 11-14 bench)
    status: {element_id: Status}
    limits: {pos: (min, max)} from formation_limits()

    Starters are processed in order; each `out` starter takes the first
    bench player who has played and keeps the formation legal. A bench
    player still to play is skipped for now but recorded as a blocker,
    as is any earlier starter still to play who could claim the same
    bench player if he ends up not playing.
    """
    xi, bench = list(squad[:STARTERS]), squad[STARTERS:]
    used, subs = set(), []

    for i in range(STARTERS):
        starter = xi[i]
        if not status[starter].out:
            continue
        for j, candidate in enumerate(bench):
            if candidate in used or not status[candidate].played:
                continue
            trial = _swap(xi, i, candidate)
            if not _valid(trial, status, limits):
                continue

            blockers = [b for b in bench[:j]
                        if b not in used and status[b].pending
                        and _valid(_swap(xi, i, b), status, limits)]
            blockers += [s for k, s in enumerate(xi[:i])
                         if status[s].pending and _valid(_swap(xi, k, candidate), status, limits)]
            subs.append(Sub(starter, candidate, tuple(blockers)))
            used.add(candidate)
            xi = trial
            break

    return xi, subs


# --- teams, matchups, table ----------------------------------------------

def _team(entry, picks_response, players, limits, final):
    squad = [p['element'] for p in sorted(picks_response['picks'], key=lambda p: p['position'])]
    lines = {e: players.line(e) for e in squad}

    if final:
        xi = squad[:STARTERS]
        subs = [(Sub(s['element_out'], s['element_in']), 'official')
                for s in picks_response.get('subs', [])]
    else:
        status = {e: players.status(e) for e in squad}
        xi, projected = autosubs(squad, status, limits)
        subs = [(s, 'locked' if s.locked else 'may_change') for s in projected]

    sub_lines = []
    for sub, label in subs:
        lines[sub.in_].sub, lines[sub.in_].sub_status = 'in', label
        lines[sub.out].sub, lines[sub.out].sub_status = 'out', label
        sub_lines.append(SubLine(sub.out, sub.in_, lines[sub.out].name, lines[sub.in_].name,
                                 label, [lines[b].name for b in sub.blockers]))

    possible, score_if_benched = [], None
    if not final:
        possible, score_if_benched = _possible_subs(squad, status, lines, limits, xi, projected)

    subbed_out = [lines[s.out] for s, _ in subs]
    bench = [lines[e] for e in squad if e not in xi and lines[e].sub != 'out']
    # Shown GK, DEF, MID, FWD like the game does once subs are applied.
    position_order = list(POSITIONS.values())
    starters = sorted((lines[e] for e in xi), key=lambda p: position_order.index(p.pos))
    score = sum(p.points for p in starters)
    unsure = sum(lines[s.in_].points - lines[s.out].points for s, label in subs if label == 'may_change')

    return TeamScore(
        entry_id=entry['entry_id'],
        league_entry=entry['id'],
        name=entry['entry_name'],
        manager=entry['player_first_name'],
        starters=starters,
        subbed_out=subbed_out,
        bench=bench,
        subs=sub_lines,
        score=score,
        score_without_unsure=score - unsure,
        playing=sum(1 for p in starters if p.state == 'live'),
        to_play=sum(1 for p in starters if p.state == 'waiting'),
        possible_subs=possible,
        score_if_benched=score_if_benched,
    )


def _possible_subs(squad, status, lines, limits, xi, projected):
    """Subs that would happen if players live on 0' never come on.

    A player whose match is in play but who hasn't appeared is most
    likely on the real bench. Re-run the projection treating him as out
    and report the new subs and the score that goes with them.
    """
    benched = {e for e in squad if lines[e].state == 'live' and not status[e].played}
    if not benched:
        return [], None
    scenario = {e: replace(s, done=True) if e in benched else s for e, s in status.items()}
    alt_xi, alt_subs = autosubs(squad, scenario, limits)
    known = {(s.out, s.in_) for s in projected}
    possible = [SubLine(s.out, s.in_, lines[s.out].name, lines[s.in_].name, 'possible')
                for s in alt_subs if (s.out, s.in_) not in known]
    alt_score = sum(lines[e].points for e in alt_xi)
    return possible, alt_score if alt_score != sum(lines[e].points for e in xi) else None


def _result(a, b):
    if a > b:
        return H2H_POINTS['win'], H2H_POINTS['loss']
    if a < b:
        return H2H_POINTS['loss'], H2H_POINTS['win']
    return H2H_POINTS['draw'], H2H_POINTS['draw']


def league_table(league, gw, scores):
    """H2H table including gameweek `gw` at `scores` {league_entry: points}.

    Earlier gameweeks come from the league's recorded match results; the
    tiebreak is total points scored.
    """
    names = {e['id']: e['entry_name'] for e in league['league_entries']}
    points = {e: 0 for e in names}
    scored = {e: 0 for e in names}

    def add(e1, p1, e2, p2):
        r1, r2 = _result(p1, p2)
        points[e1] += r1
        points[e2] += r2
        scored[e1] += p1
        scored[e2] += p2

    for m in league['matches']:
        if m['event'] < gw:
            add(m['league_entry_1'], m['league_entry_1_points'],
                m['league_entry_2'], m['league_entry_2_points'])

    def order():
        return sorted(names, key=lambda e: (-points[e], -scored[e]))

    before = order()
    for m in league['matches']:
        if m['event'] == gw:
            add(m['league_entry_1'], scores[m['league_entry_1']],
                m['league_entry_2'], scores[m['league_entry_2']])

    return [TableRow(rank, names[e], points[e], scored[e], before.index(e) + 1 - rank)
            for rank, e in enumerate(order(), start=1)]


def _fixture_minutes(live):
    """{fixture_id: minute} as the most minutes any player has in it.

    The fixture's own 'minutes' field stays 0 while a match is in play,
    but players' minutes update live.
    """
    minutes = {}
    for element in live['elements'].values():
        for items, fixture_id in element['explain']:
            for item in items:
                if item['stat'] == 'minutes':
                    minutes[fixture_id] = max(minutes.get(fixture_id, 0), item['value'])
    return minutes


def _fixture_lines(inputs):
    teams = {t['id']: t['short_name'] for t in inputs.bootstrap['teams']}
    player_minutes = _fixture_minutes(inputs.live)
    lines = [FixtureLine(
        id=f['id'],
        home=teams[f['team_h']],
        away=teams[f['team_a']],
        home_score=f['team_h_score'],
        away_score=f['team_a_score'],
        state=fixture_state(f),
        minutes=f.get('minutes') or player_minutes.get(f['id'], 0),
        kickoff=parse_time(f['kickoff_time']),
    ) for f in inputs.live['fixtures']]

    def sort_key(f):
        # In play first, then upcoming soonest-first, then finished latest-first.
        group = {'live': 0, 'upcoming': 1, 'finished': 2}[f.state]
        stamp = f.kickoff.timestamp() if f.kickoff else 0
        return group, -stamp if f.state == 'finished' else stamp

    return sorted(lines, key=sort_key)


def build_scoreboard(inputs, final=None):
    """The whole page's data for one gameweek.

    final: override Inputs.final -- tests use False to project subs on a
    past gameweek.
    """
    final = inputs.final if final is None else final
    players = _Players(inputs)
    limits = formation_limits(inputs.bootstrap)

    entries = {e['id']: e for e in inputs.league['league_entries']}
    teams = {le: _team(e, inputs.picks[e['entry_id']], players, limits, final)
             for le, e in entries.items()}

    matches = [m for m in inputs.league['matches'] if m['event'] == inputs.gw]
    matchups = [Matchup(teams[m['league_entry_1']], teams[m['league_entry_2']]) for m in matches]
    table = league_table(inputs.league, inputs.gw, {le: t.score for le, t in teams.items()})

    return Scoreboard(inputs.gw, final, matchups, _fixture_lines(inputs), table)
