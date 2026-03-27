import yaml
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / 'data'
PLAYER_INFO_FILE_PATH = DATA_DIR / 'player_info.json'
HUMAN_PLAYERS_FILE_PATH = DATA_DIR / 'human_players.yml'
PLAYER_PERFORMANCE_FILE_TEMPLATE = DATA_DIR / 'player_{}_season.json'

def load_bootstrap_data():
    with open(DATA_DIR / 'fpl_bootstrap.json', 'r') as f:
        data = json.load(f)
    return data

def dump_bootstrap_data(data):
    with open(DATA_DIR / 'fpl_bootstrap.json', 'w') as f:
        json.dump(data, f, indent=2)


def dump_player_history(player_id, data):
    with open(DATA_DIR / f'player_{player_id}_season.json', 'w') as f:
        json.dump(data, f, indent=2)


def dump_humans_to_file(humans):
    with open(HUMAN_PLAYERS_FILE_PATH, 'w') as yml:
        yaml.dump(humans, yml, default_flow_style=False)


def load_humans_from_file():
    return yaml.safe_load((HUMAN_PLAYERS_FILE_PATH).read_text())


def dump_player_info(player_info):
    with open(PLAYER_INFO_FILE_PATH, 'w') as f:
        json.dump(player_info, f, indent=2)

def load_player_info():
    player_info = None
    with open(PLAYER_INFO_FILE_PATH, 'r') as f:
        player_info = json.load(f)

    return player_info


def dump_human_teams(human_teams):
    import numpy as np
    np.save(DATA_DIR / 'team_data.npy', human_teams)


def dump_human_subs(subs):
    with open(DATA_DIR / 'human_subs.yml', 'w') as yml:
        yaml.dump(subs, yml, default_flow_style=False)

def load_human_subs():
    return yaml.safe_load((DATA_DIR / 'human_subs.yml').read_text())

def load_human_teams():
    import numpy as np
    return np.load(DATA_DIR / 'team_data.npy')


def load_player_history(player_id):
    with open(str(PLAYER_PERFORMANCE_FILE_TEMPLATE).format(player_id), 'r') as f:
        data = json.load(f)
    return data
