"""Markdown rendering for the blog.

Formatters return strings rather than printing, so sections compose into
one document. Section headings are in Serbian; column headers in English.
"""
import draft_fpl_config as config
from draft_fpl_analysis import analysis
from draft_fpl_analysis.data import BENCH, LINES

ORDINAL_LINES = LINES


def table(headers, rows):
    """A GitHub-flavoured Markdown table. Empty rows render as a note."""
    if not rows:
        return '_Nema podataka._\n'

    out = ['| ' + ' | '.join(str(h) for h in headers) + ' |',
           '| ' + ' | '.join('---' for _ in headers) + ' |']
    for row in rows:
        out.append('| ' + ' | '.join(str(cell) for cell in row) + ' |')
    return '\n'.join(out) + '\n'


def section(title, body, level=3):
    return f"{'#' * level} {title}\n\n{body}\n"


def _names(season, entry_ids):
    return ', '.join(season.name(e) for e in entry_ids)


def _signed(value):
    return f'+{value}' if value > 0 else str(value)


def _streak(streak):
    if streak is None:
        return '\u2014'
    count, outcome = streak
    return f'{count}{outcome}'


def _bold(text, when=True):
    return f'**{text}**' if when else str(text)


# -- individual sections -----------------------------------------------------

def chart_section(title, filename, caption=None):
    """Link a chart PNG that lives beside the report file.

    Takes a filename rather than drawing anything: this module returns
    strings only. `charts.py` writes the image, `main.py` names it.
    """
    body = f'![{title}]({filename})\n'
    if caption:
        body += f'\n_{caption}_\n'
    return section(title, body)


def classic_vs_h2h_section(season):
    rows = [
        [r['h2h_position'], season.name(r['entry_id']), season.team_name(r['entry_id']),
         r['record'], r['h2h_points'], r['total_points'],
         r['classic_position'], _signed(r['delta']), _streak(r['streak'])]
        for r in analysis.classic_vs_h2h(season)
    ]
    body = table(
        ['#', 'Manager', 'Team', 'W-D-L', 'H2H Pts', 'Total Pts', 'Classic #', 'Diff',
         'Streak'],
        rows,
    )
    body += ('\n_Diff je razlika izmedju klasicne i h2h pozicije. '
             'Pozitivno znaci da je h2h format bio blagonaklon._\n')
    return section('Tabela: h2h protiv klasicnog bodovanja', body)


def _upper_triangle(season, cell):
    """Matrix with only the cells above the diagonal filled.

    `cell(pair)` formats one pairing, row manager first; pairs that never
    met show a dash.
    """
    totals = analysis.pairwise_h2h(season)
    ids = season.entry_ids
    rows = []
    # Rows run first..second-to-last and columns last..second, so the filled
    # triangle sits top-left with no empty row or column.
    cols = ids[:0:-1]
    for i, row_id in enumerate(ids[:-1]):
        cells = []
        for col_id in cols:
            if ids.index(col_id) <= i:
                cells.append('')
            elif (row_id, col_id) in totals:
                cells.append(cell(totals[(row_id, col_id)]))
            else:
                cells.append('\u2014')
        rows.append([season.name(row_id), *cells])
    return table(['', *(season.name(e) for e in cols)], rows)


def h2h_record_matrix_section(season):
    body = _upper_triangle(
        season, lambda pair: '-'.join(str(n) for n in pair['record']))
    body += ('\n_W-D-L u medjusobnim mecevima, iz ugla igraca u redu._\n')
    return section('Medjusobni skor: W-D-L', body)


def h2h_points_matrix_section(season):
    def cell(pair):
        mine, theirs = pair['points']
        return (f'{_bold(mine, mine > theirs)}\u2013'
                f'{_bold(theirs, theirs > mine)}')

    body = _upper_triangle(season, cell)
    body += ('\n_Ukupni poeni u medjusobnim mecevima: red\u2013kolona. '
             'Podebljan je veci zbir._\n')
    return section('Medjusobni skor: ukupni poeni', body)


def ranked_scores_section(season, title, n=15, best=True, lineup=None):
    kwargs = {'n': n, 'best': best}
    if lineup is not None:
        kwargs['lineup'] = lineup
    rows = [
        [i, season.name(r['entry_id']), r['gw'], r['points']]
        for i, r in analysis.competition_ranks(
            analysis.ranked_gw_scores(season, **kwargs), lambda r: r['points'])
    ]
    return section(title, table(['#', 'Manager', 'GW', 'Points'], rows))


def extremes_section(season, title, best=True):
    rows = [
        [r['gw'], _names(season, r['entry_ids']), r['points']]
        for r in analysis.extremes_by_gameweek(season, best)
    ]
    return section(title, table(['GW', 'Manager', 'Points'], rows))


def extreme_counts_section(season, title, best=True):
    rows = [
        [i, season.name(r['entry_id']), r['count']]
        for i, r in analysis.competition_ranks(
            analysis.extreme_gw_counts(season, best), lambda r: r['count'])
    ]
    return section(title, table(['#', 'Manager', 'Count'], rows))


def substitution_section(season, title, n=15, best=True):
    benefits = analysis.substitution_benefits(season)
    ordered = benefits if best else list(reversed(benefits))
    rows = [
        [i, season.name(r['entry_id']), r['gw'], _signed(r['benefit'])]
        for i, r in analysis.competition_ranks(ordered[:n], lambda r: r['benefit'])
    ]
    return section(title, table(['#', 'Manager', 'GW', 'Points'], rows))


def substitution_totals_section(season):
    rows = [
        [i, season.name(r['entry_id']), _signed(r['benefit'])]
        for i, r in analysis.competition_ranks(
            analysis.substitution_totals(season), lambda r: r['benefit'])
    ]
    return section('Ukupno poena pokupljeno s klupe',
                   table(['#', 'Manager', 'Points'], rows))


def bench_totals_section(season):
    rows = [
        [i, season.name(r['entry_id']), r['points']]
        for i, r in analysis.competition_ranks(
            analysis.bench_totals(season), lambda r: r['points'])
    ]
    return section('Ukupno poena ostavljeno na klupi',
                   table(['#', 'Manager', 'Points'], rows))


def points_by_line_section(season):
    stats = analysis.points_by_line(season)
    total_rows, avg_rows = [], []
    for entry_id in season.entry_ids:
        by_line = stats[entry_id]
        name = season.name(entry_id)
        total_rows.append([name] + [by_line[line]['total'] for line in ORDINAL_LINES])
        avg_rows.append([name] + [f"{by_line[line]['average']:.2f}" for line in ORDINAL_LINES])

    total_rows.sort(key=lambda r: -sum(r[1:]))
    body = table(['Manager', *ORDINAL_LINES], total_rows)
    out = section('Ukupno poena po liniji tima', body)

    avg_rows.sort(key=lambda r: -sum(float(v) for v in r[1:]))
    out += section('Prosecno poena po liniji tima',
                   table(['Manager', *ORDINAL_LINES], avg_rows))
    return out


def squad_stat_section(season, title, stat_key, positions=None, label='Total'):
    rows = [
        [i, season.name(r['entry_id']), r['value']]
        for i, r in analysis.competition_ranks(
            analysis.squad_stat_totals(season, stat_key, positions=positions),
            lambda r: r['value'])
    ]
    return section(title, table(['#', 'Manager', label], rows))


def defcon_section(season, title='Defcon'):
    """Defensive actions alongside the points they actually earned.

    The action count on its own is misleading: only actions that carry a
    player over the per-match threshold (10 for defenders, 12 for the
    rest) score anything, so a big number can be worth nothing.
    """
    rows = []
    for i, r in analysis.competition_ranks(
            analysis.defcon_returns(season), lambda r: r['points']):
        per_point = '\u2014' if r['per_point'] is None else r['per_point']
        rows.append([i, season.name(r['entry_id']),
                     r['actions'], r['points'], r['returns'], per_point])

    body = table(['#', 'Manager', 'Akcije', 'Poeni', 'Nagradjeno', 'Akcija/poen'],
                 rows)
    body += ('\n_Defcon donosi 2 poena kad igrac u jednom mecu skupi 10 akcija '
             '(odbrana) ili 12 (vezni i napadaci). Golmani ne uzimaju defcon. '
             'Akcije ispod praga ne vrede nista, pa velik broj akcija ne mora '
             'znaciti poene._\n')
    return section(title, body)


def spotlight_section(season, title, player_name, position, top_n=5):
    result = analysis.player_rank_spotlight(season, player_name, position, top_n)
    rows = [[r['rank'], r['name'], r['value']] for r in result['leaders']]

    if result['spotlight'] and not result['in_top']:
        rows.append(['...', '...', '...'])
        spot = result['spotlight']
        rows.append([spot['rank'], f"**{spot['name']}**", spot['value']])

    body = table(['#', 'Player', 'Points'], rows)
    if result['spotlight'] is None:
        body += f'\n_{player_name} nije pronadjen medju {position} igracima._\n'
    elif result['in_top']:
        body += f'\n_{player_name} je u top {top_n}._\n'
    return section(title, body)


SPOTLIGHT_LINES = {'GK': 'golmana', 'DEF': 'odbrambenih', 'MID': 'veznjaka',
                   'FWD': 'napadaca'}


def configured_spotlight_section(season):
    """The spotlight named in DFPL_SPOTLIGHT_PLAYER, or None when unset."""
    player = config.get('DFPL_SPOTLIGHT_PLAYER')
    if not player:
        return None
    position = config.get('DFPL_SPOTLIGHT_POSITION', 'FWD').upper()
    line = SPOTLIGHT_LINES.get(position, position)
    return spotlight_section(season, f'Da li je {player} u top 5 {line}?',
                             player, position)


def score_stats_section(season):
    stats = analysis.team_score_statistics(season)
    rows = [
        [season.name(entry_id), s['total'], f"{s['avg']:.2f}", f"{s['median']:.2f}",
         s['min'], s['max'], s['std_dev'], s['coefficient_of_variation'],
         s['consistency_rank']]
        for entry_id, s in stats.items()
    ]
    rows.sort(key=lambda r: -r[1])
    return section(
        'Statistika poena po timu',
        table(['Manager', 'Total', 'Avg', 'Median', 'Min', 'Max',
               'Std Dev', 'CV (%)', 'Consistency'], rows),
    )


def this_gameweek_section(season):
    """Body only -- the group heading in build() already names this section."""
    gw = season.current_gw
    if not gw:
        return '_Sezona jos nije pocela._\n'

    grid = analysis.score_grid(season)
    rows = sorted(
        ([season.name(e), by_gw[gw]] for e, by_gw in grid.items()),
        key=lambda r: -r[1],
    )
    body = table(['#', 'Manager', 'Points'],
                 [[i, *r] for i, r in analysis.competition_ranks(rows, lambda r: r[1])])

    results = []
    for match in season.matches:
        if match['event'] != gw or not match['finished']:
            continue
        home = season.entry_from_league_entry(match['league_entry_1'])
        away = season.entry_from_league_entry(match['league_entry_2'])
        home_pts = match['league_entry_1_points']
        away_pts = match['league_entry_2_points']
        results.append([
            _bold(season.name(home), home_pts > away_pts),
            _bold(home_pts, home_pts > away_pts),
            _bold(away_pts, away_pts > home_pts),
            _bold(season.name(away), away_pts > home_pts),
        ])
    if results:
        body += '\n' + table(['Home', 'Pts', 'Pts', 'Away'], results)

    return body


# -- document ----------------------------------------------------------------

def build(season, charts=None):
    """Assemble the full report as one Markdown document.

    Groups are h2, individual stats h3, so the post has a usable outline.

    `charts` maps a chart key to the image filename to link, e.g.
    {'h2h': 'gw02-h2h.png'}. Omitted keys are simply not linked, so a
    report built without charts renders exactly as it did before.
    """
    charts = charts or {}
    gw = season.current_gw

    table_sections = [
        classic_vs_h2h_section(season),
        h2h_record_matrix_section(season),
        h2h_points_matrix_section(season),
        score_stats_section(season),
    ]
    if charts.get('h2h'):
        table_sections.append(chart_section(
            'Kretanje na tabeli (head-to-head)', charts['h2h'],
            'Pozicija posle svakog odigranog gameweeka. '
            'Isti broj poena znaci deljeno mesto.',
        ))
    if charts.get('classic'):
        table_sections.append(chart_section(
            'Kretanje na tabeli (klasicno bodovanje)', charts['classic'],
            'Kako bi tabela izgledala da se broje samo ukupni poeni, '
            'bez head-to-head meceva.',
        ))

    groups = [
        (f'Ovaj gameweek (GW {gw})' if gw else 'Ovaj gameweek',
         [this_gameweek_section(season)]),
        ('Tabela', table_sections),
        ('Rekordi', [
            ranked_scores_section(season, 'Najbolji broj poena po GW', n=15, best=True),
            ranked_scores_section(season, 'Najgori broj poena po GW', n=15, best=False),
            extremes_section(season, 'Najbolji skor po GW', best=True),
            extremes_section(season, 'Najgori skor po GW', best=False),
            extreme_counts_section(season, 'Broj najboljih GW', best=True),
            extreme_counts_section(season, 'Broj najgorih GW', best=False),
        ]),
        ('Klupa', [
            substitution_section(season, 'Najvise poena pokupljeno s klupe', best=True),
            substitution_totals_section(season),
            ranked_scores_section(season, 'Najvise poena ostavljeno na klupi',
                                  n=15, best=True, lineup=BENCH),
            bench_totals_section(season),
        ]),
        ('Linije tima', [points_by_line_section(season)]),
        ('Disciplina i odbrana', [
            squad_stat_section(season, 'Zuti kartoni', 'yellow_cards', label='Yellows'),
            squad_stat_section(season, 'Crveni kartoni', 'red_cards', label='Reds'),
            defcon_section(season),
            squad_stat_section(season, 'Broj klin šitova', 'clean_sheets',
                               positions=('GK',), label='Clean sheets'),
        ]),
    ]
    spotlight = configured_spotlight_section(season)
    if spotlight:
        groups.append(('Igraci', [spotlight]))

    parts = [f'# Draft FPL \u2014 izvestaj posle GW {gw}\n']
    for title, sections in groups:
        parts.append(f'## {title}\n')
        parts.extend(sections)
    parts.append(f'\n---\n_Podaci preuzeti: {season.fetched_at}._\n')
    return '\n'.join(parts)
