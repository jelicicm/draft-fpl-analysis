"""All network access to the Draft FPL API.

Every function here performs HTTP requests and is therefore only ever
called under the --fetch flag. Analysis and reporting read from cache.
"""
import numpy as np
import requests

import draft_fpl_config as config
from draft_fpl_analysis import fileops

URL_BOOTSTRAP = 'https://draft.premierleague.com/api/bootstrap-static'
URL_PLAYER_ALL_GW = 'https://draft.premierleague.com/api/element-summary/{0}'
URL_TEAM_PER_GW = 'https://draft.premierleague.com/api/entry/{0}/event/{1}'
URL_LEAGUE_DETAILS = 'https://draft.premierleague.com/api/league/{0}/details'
URL_GAME = 'https://draft.premierleague.com/api/game'

TOTAL_GWS = 38
SQUAD_SIZE = 15

POSITIONS = {1: 'GK', 2: 'DEF', 3: 'MID', 4: 'FWD'}

# Per-gameweek stats kept for each player. 'total_points' drives every
# score-based stat; the rest power discipline, defcon and clean sheets.
TRACKED_STATS = (
    'total_points',
    'minutes',
    'goals_scored',
    'assists',
    'clean_sheets',
    'goals_conceded',
    'own_goals',
    'penalties_saved',
    'penalties_missed',
    'yellow_cards',
    'red_cards',
    'saves',
    'bonus',
    'bps',
    'starts',
    'defensive_contribution',
    'clearances_blocks_interceptions',
    'recoveries',
    'tackles',
)


def _get(url):
    response = requests.get(url)
    response.raise_for_status()
    return response.json()


def fetch_game_status():
    """Current gameweek and whether it has settled -- a ~150 byte request.

    Cheap enough to call before deciding whether a full fetch is worth it.
    """
    data = _get(URL_GAME)
    return {
        'current_gw': data['current_event'],
        'finished': bool(data['current_event_finished']),
        'waivers_processed': bool(data.get('waivers_processed', False)),
        'next_gw': data.get('next_event'),
    }


def fetch_bootstrap():
    data = _get(URL_BOOTSTRAP)
    fileops.dump_bootstrap(data)
    return data


def fetch_league_details():
    data = _get(URL_LEAGUE_DETAILS.format(config.league_id()))
    fileops.dump_league_details(data)
    return data


def managers_from_league(details):
    """Build the canonical ID mapping from the league API.

    Resolves the three competing identifiers in one place:
      entry_id     -> used by /entry/{id}/event/{gw}
      league_entry -> used by matches and standings
      team_idx     -> our roster array row (assigned here, by entry_id)
    """
    entries = sorted(details['league_entries'], key=lambda e: e['entry_id'])
    managers = {}
    for team_idx, entry in enumerate(entries):
        managers[entry['entry_id']] = {
            'league_entry': entry['id'],
            'team_idx': team_idx,
            'name': f"{entry['player_first_name']} {entry['player_last_name']}",
            'team': entry['entry_name'],
            'short_name': entry['short_name'],
        }
    fileops.dump_managers(managers)
    return managers


def _blank_gw_stats():
    return {stat: 0 for stat in TRACKED_STATS}


def fetch_player_performance(player_id):
    """Return {gw: {stat: value}} for one player, all 38 gameweeks.

    Doubles (two fixtures in one GW) are summed, matching the way the
    game itself scores them.
    """
    data = _get(URL_PLAYER_ALL_GW.format(player_id))

    performance = {gw: _blank_gw_stats() for gw in range(1, TOTAL_GWS + 1)}

    for entry in data['history']:
        gw = int(entry['event'])
        for stat in TRACKED_STATS:
            performance[gw][stat] += int(entry.get(stat, 0) or 0)

    return performance


def fetch_player_data():
    bootstrap = fetch_bootstrap()
    elements = bootstrap['elements']

    player_info = {}
    milestones = set(range(10, 101, 10))

    print(f'Fetching per-gameweek stats for {len(elements)} players...')
    for idx, element in enumerate(elements):
        player_id = int(element['id'])
        player_info[player_id] = {
            'name': f"{element['first_name']} {element['second_name']}",
            'web_name': element['web_name'],
            'position': POSITIONS.get(element['element_type'], 'UNK'),
            'performance': fetch_player_performance(player_id),
        }

        percentage = int(((idx + 1) / len(elements)) * 100)
        if percentage in milestones:
            print(f'  {percentage} %')
            milestones.remove(percentage)

    fileops.dump_player_info(player_info)
    return player_info


def fetch_human_teams(managers):
    """Fetch each manager's 15-man roster for every gameweek.

    Roster positions come back post-substitution: an auto-subbed player
    already occupies a starting slot (0-10) and the player they replaced
    sits on the bench (11-14).
    """
    rosters = np.zeros((len(managers), TOTAL_GWS, SQUAD_SIZE), dtype=int)
    subs = {}

    print(f'Fetching rosters for {len(managers)} teams. This will take a while...')
    for entry_id, manager in managers.items():
        team_idx = manager['team_idx']
        for gw in range(1, TOTAL_GWS + 1):
            try:
                data = _get(URL_TEAM_PER_GW.format(entry_id, gw))
            except requests.exceptions.HTTPError:
                continue  # gameweek not played yet

            for pick in data['picks']:
                rosters[team_idx, gw - 1, pick['position'] - 1] = pick['element']

            for sub in data.get('subs', []):
                event = int(sub['event'])
                subs.setdefault(event, {}).setdefault(entry_id, []).append(
                    {'in': sub['element_in'], 'out': sub['element_out']}
                )

    fileops.dump_rosters(rosters)
    fileops.dump_subs(subs)
    return rosters, subs


def fetch_all():
    """Refresh every cached file. The only entry point that hits the network."""
    details = fetch_league_details()
    managers = managers_from_league(details)
    fetch_player_data()
    fetch_human_teams(managers)
    when = fileops.stamp_fetch_time()
    print(f'Fetch complete at {when}')
