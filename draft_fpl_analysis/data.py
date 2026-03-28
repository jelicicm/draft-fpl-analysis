from draft_fpl_analysis import api, fileops


def player_data(fetch=False):
    if fetch:
        return api.fetch_player_data()
    return fileops.load_player_info()


def human_teams(fetch=False):
    if fetch:
        return api.fetch_human_teams()
    teams = fileops.load_human_teams()
    subs = fileops.load_human_subs()
    return teams, subs


def team_names():
    humans = fileops.load_humans_from_file()
    team_ids = list(humans.keys())
    return {idx: humans[team_id]['name'] for idx, team_id in enumerate(team_ids)}


def team_id_to_name():
    humans = fileops.load_humans_from_file()
    return {team_id: humans[team_id]['name'] for team_id in humans}


def player_performances_in_gws(player_id, start_gw=0, end_gw=38):
    player_info = player_data().get(str(player_id), None)
    performance = player_info['performance']
    return {str(gw): performance.get(str(gw), 0) for gw in range(start_gw, end_gw + 1)}


def team_in_gw(team_id, gw):
    team_ids = list(fileops.load_humans_from_file().keys())
    teams, _ = human_teams()
    team_idx = team_ids.index(team_id)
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
