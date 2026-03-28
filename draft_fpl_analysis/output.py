from draft_fpl_analysis import fileops
import numpy as np
from tabulate import tabulate

_humans = fileops.load_humans_from_file()
_team_ids = list(_humans.keys())
TEAM_NAMES = {idx: _humans[tid]['name'] for idx, tid in enumerate(_team_ids)}
TEAM_ID_NAMES = {tid: _humans[tid]['name'] for tid in _humans}


def _print_table(headers, table_data, message=''):
    if message:
        print(message)
    print(tabulate(table_data, headers=headers, tablefmt='grid'))
    if message:
        print('\n\n')


def print_ranked_scores(gw_scores, to_show=5, message='', best=True):
    if best:
        flat_indices = np.argpartition(gw_scores.ravel(), -to_show)[-to_show:]
        flat_indices = flat_indices[np.argsort(gw_scores.ravel()[flat_indices])][::-1]
        num_to_show = to_show
    else:
        masked_scores = np.ma.masked_equal(gw_scores, 0)
        flat_masked = masked_scores.ravel()
        valid_indices = np.where(~flat_masked.mask)[0]
        valid_scores = flat_masked[valid_indices].compressed()

        num_to_show = min(to_show, len(valid_scores))
        smallest_indices = np.argpartition(valid_scores, num_to_show-1)[:num_to_show]
        smallest_indices = smallest_indices[np.argsort(valid_scores[smallest_indices])]

        flat_indices = valid_indices[smallest_indices]

    top_locations = np.unravel_index(flat_indices, gw_scores.shape)

    table_data = []
    for i in range(num_to_show):
        team_idx = top_locations[0][i]
        gw = top_locations[1][i]
        score = gw_scores[team_idx, gw]
        table_data.append([i+1, TEAM_NAMES[team_idx], gw+1, score])

    _print_table(['Pos', 'Team', 'GW', 'Score'], table_data, message)


def print_substitution_benefits(benefits, to_show=10, message=''):
    table_data = []
    for i, item in enumerate(benefits[:to_show]):
        team_name = TEAM_ID_NAMES[item['team_id']]
        table_data.append([i+1, team_name, item['gw'], item['benefit']])

    _print_table(['Rank', 'Team', 'GW', 'Benefit'], table_data, message)


def print_total_substitution_benefits(benefits, message='Total substitution benefits:'):
    table_data = []
    sorted_totals = sorted(benefits.items(), key=lambda x: -x[1])

    for i, item in enumerate(sorted_totals):
        team_name = TEAM_ID_NAMES[item[0]]
        table_data.append([i+1, team_name, item[1]])

    _print_table(['Rank', 'Team', 'Benefit'], table_data, message)


def print_points_by_position(position_data, headers, extract_fn, message=''):
    table_data = []
    for team_idx, position_stats in position_data.items():
        row = [TEAM_NAMES[team_idx]] + [extract_fn(position_stats[pos]) for pos in ('GK', 'DEF', 'MID', 'FWD')]
        table_data.append(row)

    _print_table(headers, table_data, message)


def print_lowest_score_by_gw(lowest_score_by_gw, message='Lowest score by GW'):
    table_data = []
    for gw, gw_scores in lowest_score_by_gw.items():
        team_idx = gw_scores['team_id']
        row = [gw, TEAM_NAMES[team_idx], gw_scores['points']]
        if row[2] > 0:
            table_data.append(row)

    table_data.sort(key=lambda x: int(x[0]), reverse=False)
    _print_table(['Gameweek', 'Team', 'Points'], table_data, message)


def print_score_stats(score_stats, message='Team score statistics:'):
    headers = ['Team', 'Total', 'Avg per GW', 'Median', 'Min in GW', 'Max in GW', 'Std Dev', 'Coeff of Var (%)', 'Consistency Rank']
    table_data = []

    for team_idx, stats in score_stats.items():
        row = [TEAM_NAMES[team_idx],
               stats['total'],
               f"{stats['avg']:.2f}",
               f"{stats['median']:.2f}",
               stats['min'],
               stats['max'],
               stats['std_dev'],
               stats['coefficient_of_variation'],
               stats['consistency_rank']
            ]
        table_data.append(row)

    table_data.sort(key=lambda x: x[1], reverse=True)
    _print_table(headers, table_data, message)
