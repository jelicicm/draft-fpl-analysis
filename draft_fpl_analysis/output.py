from draft_fpl_analysis import fileops, fpldata
import numpy as np
from tabulate import tabulate

def print_scores(gw_scores, to_show=5, message=''):

    if message:
        print(message)

    flat_indices = np.argpartition(gw_scores.ravel(), -to_show)[-to_show:]

    # Sort these indices by actual values (descending)
    flat_indices = flat_indices[np.argsort(gw_scores.ravel()[flat_indices])][::-1]

    # Convert flat indices to 2D coordinates
    top_locations = np.unravel_index(flat_indices, gw_scores.shape)

    team_ids = fileops.load_humans_from_file()
    team_mapping = list(team_ids.keys())

    # Display results
    table_data = []
    for i in range(to_show):
        team_id = team_mapping[top_locations[0][i]]
        gw = top_locations[1][i]
        score = gw_scores[top_locations][i]
        table_data.append([i+1, team_ids[team_id]['name'], gw+1, score])

    print(tabulate(table_data, headers=['Pos', 'Team', 'GW', 'Score'], tablefmt='grid'))

    if message:
        print('\n\n')


def print_min_scores(gw_scores, to_show=5, message=''):

    if message:
        print(message)

    # Create a masked array where zeros are masked
    masked_scores = np.ma.masked_equal(gw_scores, 0)
    
    # Flatten and get valid (non-zero) indices
    flat_masked = masked_scores.ravel()
    valid_indices = np.where(~flat_masked.mask)[0]
    valid_scores = flat_masked[valid_indices].compressed()
    
    # Get indices of smallest values
    num_to_show = min(to_show, len(valid_scores))
    smallest_indices = np.argpartition(valid_scores, num_to_show-1)[:num_to_show]
    smallest_indices = smallest_indices[np.argsort(valid_scores[smallest_indices])]
    
    # Map back to original array indices
    original_indices = valid_indices[smallest_indices]
    top_locations = np.unravel_index(original_indices, gw_scores.shape)

    team_ids = fileops.load_humans_from_file()
    team_mapping = list(team_ids.keys())

    # Display results
    table_data = []
    for i in range(num_to_show):
        team_id = team_mapping[top_locations[0][i]]
        gw = top_locations[1][i]
        score = gw_scores[top_locations[0][i], top_locations[1][i]]
        table_data.append([i+1, team_ids[team_id]['name'], gw+1, score])

    print(tabulate(table_data, headers=['Pos', 'Team', 'GW', 'Score'], tablefmt='grid'))

    if message:
        print('\n\n')


def print_substitution_benefits(benefits, to_show=10, message=''):
    if message:
        print(message)

    table_data = []
    team_ids = fileops.load_humans_from_file()

    for i, item in enumerate(benefits[:to_show]):
        team_name = team_ids[item['team_id']]['name']
        table_data.append([i+1, team_name, item['gw'], item['benefit']])
    
    print(tabulate(table_data, headers=['Rank', 'Team', 'GW', 'Benefit'], tablefmt='grid'))
    
    if message:
        print('\n\n')

def print_total_substitution_benefits(benefits, message='Total substitution benefits:'):
    if message:
        print(message)

    table_data = []
    team_ids = fileops.load_humans_from_file()

    sorted_totals = sorted(benefits.items(), key=lambda x: -x[1])
    
    for i, item in enumerate(sorted_totals):
        team_name = team_ids[item[0]]['name']
        table_data.append([i+1, team_name, item[1]])
    
    print(tabulate(table_data, headers=['Rank', 'Team', 'Benefit'], tablefmt='grid'))
    
    if message:
        print('\n\n')

def print_total_points_by_position(total_points_by_position, message='Total points by position:'):
    if message:
        print(message)

    team_ids = fileops.load_humans_from_file()
    team_mapping = list(team_ids.keys())

    headers = ['Team', 'GK', 'DEF', 'MID', 'FWD']
    table_data = []

    for team_idx, position_points in total_points_by_position.items():
        team_id = team_mapping[team_idx]
        team_name = team_ids[team_id]['name']
        row = [team_name] + [position_points['GK'],
                              position_points['DEF'],
                              position_points['MID'],
                              position_points['FWD']]
        table_data.append(row)

    print(tabulate(table_data, headers=headers, tablefmt='grid'))

    if message:
        print('\n\n')


def print_average_points_by_position(avg_points_by_position, message='Average points by position:'):
    if message:
        print(message)

    team_ids = fileops.load_humans_from_file()
    team_mapping = list(team_ids.keys())

    headers = ['Team', 'GK Avg', 'DEF Avg', 'MID Avg', 'FWD Avg']
    table_data = []

    for team_idx, position_stats in avg_points_by_position.items():
        team_id = team_mapping[team_idx]
        team_name = team_ids[team_id]['name']

        row = [team_name,
               position_stats['GK']['average'],
               position_stats['DEF']['average'],
               position_stats['MID']['average'],
               position_stats['FWD']['average']]
        table_data.append(row)

    print(tabulate(table_data, headers=headers, tablefmt='grid'))

    if message:
        print('\n\n')

def print_lowest_score_by_gw(lowest_score_by_gw, message='Lowest score by GW'):
    if message:
        print(message)

    team_ids = fileops.load_humans_from_file()
    team_mapping = list(team_ids.keys())

    headers = ['Gameweek', 'Team', 'Points']
    table_data = []

    for gw, gw_scores in lowest_score_by_gw.items():
        team_idx = gw_scores['team_id']
        team_id = team_mapping[team_idx]
        team_name = team_ids[team_id]['name']

        row = [gw,
               team_name,
               gw_scores['points']]

        if (row[2] > 0):
            table_data.append(row)

    table_data.sort(key=lambda x: int(x[0]), reverse=False)
    print(tabulate(table_data, headers=headers, tablefmt='grid'))

    if message:
        print('\n\n')


def print_score_stats(score_stats, message='Team score statistics:'):
    if message:
        print(message)

    team_ids = fileops.load_humans_from_file()
    team_mapping = list(team_ids.keys())

    headers = ['Team', 'Total', 'Avg per GW', 'Median', 'Min in GW', 'Max in GW', 'Std Dev', 'Coeff of Var (%)', 'Consistency Rank']
    table_data = []

    for team_idx, stats in score_stats.items():
        team_id = team_mapping[team_idx]
        team_name = team_ids[team_id]['name']

        row = [team_name,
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

    print(tabulate(table_data, headers=headers, tablefmt='grid'))

    if message:
        print('\n\n')
