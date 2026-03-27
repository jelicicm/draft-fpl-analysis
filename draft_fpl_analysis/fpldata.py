import requests
import json
import numpy as np

from draft_fpl_analysis import fileops

URL_PLAYER_ALL_GW = 'https://draft.premierleague.com/api/element-summary/{0}'
URL_TEAM_PER_GW = 'https://draft.premierleague.com/api/entry/{0}/event/{1}'
URL_PLAYER_DATA = 'https://draft.premierleague.com/api/bootstrap-static'

def fetch_bootstrap_data():
    response = requests.get(URL_PLAYER_DATA)
    response.raise_for_status()
    data = response.json()

    fileops.dump_bootstrap_data(data)

    return data

def fetch_player_data():

    data = fetch_bootstrap_data()

    players = data['elements']

    player_info = {}

    def to_position(element_type):
        # element_type: 1=GK, 2=DEF, 3=MID, 4=FWD
        mapping = {
            1: 'GK',
            2: 'DEF',
            3: 'MID',
            4: 'FWD'
        }
        return mapping.get(element_type, 'UNK')

    milestones = set(range(10, 101, 10))
    for idx, player in enumerate(players):
        player_id = int(player['id'])

        element = [d for d in data['elements'] if d['id'] == player_id][0]

        player_info[player_id] = {
            'name': f"{player['first_name']} {player['second_name']}",
            'position': to_position(element['element_type']),
            'performance': fetch_player_performance(player_id)
        }
        percentage = int(((idx + 1) / len(players)) * 100)
        if percentage in milestones:
            print(f'Done {percentage:.1f} %')
            milestones.remove(percentage)

    fileops.dump_player_info(player_info)

    return player_info


def player_data(fetch=False):
    player_info = None
    
    if fetch:
        player_info = fetch_player_data()
    else:
        player_info = fileops.load_player_info()

    return player_info


def fetch_player_performance(player_id):
    player_url = URL_PLAYER_ALL_GW.format(player_id)

    response = requests.get(player_url)
    response.raise_for_status()
    data = response.json()

#    fileops.dump_player_history(player_id, data)

    # Create a list for all 38 gameweeks, initialized with 0 points
    player_performance = {gw: 0 for gw in range(1, 39)}
    
    # Fill in actual scores from history
    for d in data['history']:
        gw = int(d['event'])
        points = int(d['total_points'])
        player_performance[gw] += points
    
    return player_performance


def human_teams(fetch=False):

    teams = None
    subs = None

    if fetch:
        teams, subs = fetch_human_teams()
    else:
        teams = fileops.load_human_teams()
        subs = fileops.load_human_subs()

    return teams, subs



def fetch_human_teams():
    team_ids = fileops.load_humans_from_file().keys()

    team_data = np.zeros((8, 38, 15), dtype=int)
    subs = {}

    print(f'Fetching player data for {len(team_ids)} [human] teams. This will take a while...')
    for team_idx, team_id in enumerate(team_ids):
        for gw in range(1, 39):

            try:
                response = requests.get(URL_TEAM_PER_GW.format(team_id, gw))
                response.raise_for_status()
                data = response.json()
                gw_team = [{d['element']: d['position']} for d in data['picks']]
                
                if (len(data['subs']) > 0):
                    # check how this looks like
                    for sub in data['subs']:
                        event = int(sub['event'])
                        
                        if event not in subs:
                            subs[event] = {}
                        if team_id not in subs[event]:
                            subs[event][team_id] = []
                        
                        subs[event][team_id].append({'in': sub['element_in'], 'out': sub['element_out']})

                # Fill in the player IDs
                for player_dict in gw_team:
                    for player_id, position in player_dict.items():
                        team_data[team_idx, gw - 1, position - 1] = player_id
            
            except requests.exceptions.HTTPError as e:
                continue

    fileops.dump_human_teams(team_data)
    fileops.dump_human_subs(subs)

    return team_data, subs


def player_performances_in_gws(player_id, start_gw=0, end_gw=38):
    player_info = player_data().get(str(player_id), None)
    performance = player_info['performance']

    return {str(gw): performance.get(str(gw), 0) for gw in range(start_gw, end_gw + 1)}


def team_in_gw(team_id, gw):

    team_ids = fileops.load_humans_from_file().keys()
    teams, _ = human_teams()

    team_idx = list(team_ids).index(team_id)
    return teams[team_idx, gw - 1, :]


def printable_team(team_id_list):
    player_info = player_data()

    team_list = []
    for player_id in team_id_list:
        player = player_info.get(str(player_id), None)
        team_list.append(f"{player['name']}")

    return team_list


def team_points_in_gw(team_id, gw):

    team = team_in_gw(team_id, gw)
    player_info = player_data()

    gw_points = 0
    for position in range(11):
        player_id = team[position]
        player_points = player_info.get(str(player_id), None)
        gw_points += player_points['performance'].get(str(gw), 0)

    return gw_points
