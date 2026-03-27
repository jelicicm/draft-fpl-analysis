import numpy as np


def is_valid_formation(team):
    from collections import Counter

    position_limits = {
        'GK': (1, 1),
        'DEF': (3, 5),
        'MID': (2, 5),
        'FWD': (1, 3)
    }

    position_counts = Counter()
    for player in team:
        position_counts[player['position']] += 1

    for position, (min_count, max_count) in position_limits.items():
        if not (min_count <= position_counts[position] <= max_count):
            return False

    return True


def gameweek_scores(human_teams, player_info, indices=(0, 11)):
    # Create array to hold scores: 8 teams x 38 gameweeks
    scores = np.zeros((8, 38), dtype=int)

    for team_idx in range(human_teams.shape[0]):  # 8 teams
        for gw in range(human_teams.shape[1]):  # 38 gameweeks
            team_score = 0
            for position in range(*indices):  # Only first 11 positions
                player_id = human_teams[team_idx, gw, position]
                if player_id > 0:  # if there's a player in this position
                    # Find player in player_info list
                    player_data = player_info.get(str(player_id), None)
                    if player_data and 'performance' in player_data:
                        # Get score for this gameweek (gw is 0-indexed, but performance dict uses 1-indexed keys)
                        player_score = player_data['performance'].get(str(gw + 1), 0)
                        team_score += player_score
            scores[team_idx, gw] = team_score

    return scores


def substitution_benefits(subs, player_info):
    # Store benefits per team per gameweek
    benefits = []
    
    for gw, teams in subs.items():
        for team_id, sub_list in teams.items():
            gw_benefit = 0
            for sub in sub_list:
                player_in = sub['in']
                player_out = sub['out']
                
                # Find performance for players
                player_in_data = player_info.get(str(player_in), None)
                player_out_data = player_info.get(str(player_out), None)
                
                score_in = 0
                score_out = 0
                
                if player_in_data and 'performance' in player_in_data:
                    score_in = player_in_data['performance'].get(str(gw), 0)
                
                if player_out_data and 'performance' in player_out_data:
                    score_out = player_out_data['performance'].get(str(gw), 0)
                
                gw_benefit += (score_in - score_out)
            
            benefits.append({'team_id': team_id, 'gw': gw, 'benefit': gw_benefit})
    
    # Sort by benefit (descending), then by gameweek
    benefits.sort(key=lambda x: (-x['benefit'], x['gw']))
    
    return benefits


def total_substitution_benefits_by_team(subs, player_info):
    # Get all substitution benefits
    benefits = substitution_benefits(subs, player_info)
    
    # Dictionary to store total benefits per team
    team_totals = {}
    
    for benefit in benefits:
        team_id = benefit['team_id']
        if team_id not in team_totals:
            team_totals[team_id] = 0
        team_totals[team_id] += benefit['benefit']
    
    return team_totals


def points_by_position(human_teams, player_info, indices=(0, 11)):
    # Dictionary to store results: {team_idx: {position: total_points}}
    team_position_points = {}
    
    # Debug: Check what positions exist
    positions_found = set()
    
    for team_idx in range(human_teams.shape[0]):  # 8 teams
        team_position_points[team_idx] = {'GK': 0, 'DEF': 0, 'MID': 0, 'FWD': 0}
        
        for gw in range(human_teams.shape[1]):  # 38 gameweeks
            for position in range(*indices):  # First 11 positions
                player_id = human_teams[team_idx, gw, position]
                if player_id > 0:
                    # Find player in player_info list
                    player_data = player_info.get(str(player_id), None)
                    if player_data and 'performance' in player_data:
                        player_position = player_data.get('position', 'Unknown')
                        positions_found.add(player_position)
                        
                        # Get score for this gameweek
                        player_score = player_data['performance'].get(str(gw + 1), 0)
                        
                        if player_position in team_position_points[team_idx]:
                            team_position_points[team_idx][player_position] += player_score
    
    print(f"Positions found in data: {positions_found}")
    return team_position_points
    
    return team_position_points


def lowest_score_by_gameweek(human_teams, player_info, indices=(0, 11)):
    # Dictionary to store results: {gw: {'team_id': x, 'points': y}}
    lowest_scores = {}
    
    for gw in range(human_teams.shape[1]):  # 38 gameweeks
        gw_scores = {}  # Store all team scores for this gameweek
        
        for team_idx in range(human_teams.shape[0]):  # 8 teams
            team_score = 0
            
            for position in range(*indices):  # First 11 positions
                player_id = human_teams[team_idx, gw, position]
                if player_id > 0:
                    # Find player in player_info
                    player_data = player_info.get(str(player_id), None)
                    if player_data and 'performance' in player_data:
                        # Get score for this gameweek
                        player_score = player_data['performance'].get(str(gw + 1), 0)
                        team_score += player_score
            
            gw_scores[team_idx] = team_score
        
        # Find the team with lowest score for this gameweek
        if gw_scores:
            min_team_id = min(gw_scores, key=gw_scores.get)
            lowest_scores[str(gw + 1)] = {
                'team_id': min_team_id,
                'points': gw_scores[min_team_id]
            }
    
    return lowest_scores


def average_points_by_position(human_teams, player_info, indices=(0, 11)):
    # Dictionary to store results: {team_id: {position: {'total': x, 'count': y, 'average': z}}}
    team_position_stats = {}
    
    for team_idx in range(human_teams.shape[0]):  # 8 teams
        team_position_stats[team_idx] = {
            'GK': {'total': 0, 'count': 0, 'average': 0.0},
            'DEF': {'total': 0, 'count': 0, 'average': 0.0},
            'MID': {'total': 0, 'count': 0, 'average': 0.0},
            'FWD': {'total': 0, 'count': 0, 'average': 0.0}
        }
        
        for gw in range(human_teams.shape[1]):  # 38 gameweeks
            for position in range(*indices):  # First 11 positions
                player_id = human_teams[team_idx, gw, position]
                if player_id > 0:
                    # Find player in player_info
                    player_data = player_info.get(str(player_id), None)
                    if player_data and 'performance' in player_data:
                        player_position = player_data.get('position', 'Unknown')
                        
                        # Get score for this gameweek
                        player_score = player_data['performance'].get(str(gw + 1), 0)
                        
                        if player_position in team_position_stats[team_idx]:
                            team_position_stats[team_idx][player_position]['total'] += player_score
                            team_position_stats[team_idx][player_position]['count'] += 1
        
        # Calculate averages
        for position in team_position_stats[team_idx]:
            stats = team_position_stats[team_idx][position]
            if stats['count'] > 0:
                stats['average'] = round(stats['total'] / stats['count'], 2)
    
    return team_position_stats
