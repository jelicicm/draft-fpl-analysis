"""Disk I/O for cached API data. No logic beyond serialisation.

Cache files are season-stamped (data/2627/...) so previous seasons stay
readable instead of being overwritten by a refetch.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml

import draft_fpl_config as config

DATA_DIR = Path(__file__).resolve().parent / 'data'
CURRENT_SEASON = config.season()

BOOTSTRAP_FILE = 'fpl_bootstrap.json'
PLAYER_INFO_FILE = 'player_info.json'
MANAGERS_FILE = 'managers.yml'
ROSTERS_FILE = 'rosters.npy'
SUBS_FILE = 'subs.yml'
LEAGUE_DETAILS_FILE = 'league_details.json'
FETCHED_AT_FILE = 'fetched_at.txt'


def season_dir(season=CURRENT_SEASON):
    path = DATA_DIR / season
    path.mkdir(parents=True, exist_ok=True)
    return path


def _json_path(name, season):
    return season_dir(season) / name


def _dump_json(name, payload, season=CURRENT_SEASON):
    with open(_json_path(name, season), 'w') as f:
        json.dump(payload, f, indent=2)


def _load_json(name, season=CURRENT_SEASON):
    with open(_json_path(name, season), 'r') as f:
        return json.load(f)


def _dump_yaml(name, payload, season=CURRENT_SEASON):
    with open(_json_path(name, season), 'w') as f:
        yaml.dump(payload, f, default_flow_style=False, allow_unicode=True)


def _load_yaml(name, season=CURRENT_SEASON):
    return yaml.safe_load(_json_path(name, season).read_text())


def dump_bootstrap(data, season=CURRENT_SEASON):
    _dump_json(BOOTSTRAP_FILE, data, season)


def load_bootstrap(season=CURRENT_SEASON):
    return _load_json(BOOTSTRAP_FILE, season)


def dump_player_info(player_info, season=CURRENT_SEASON):
    _dump_json(PLAYER_INFO_FILE, player_info, season)


def load_player_info(season=CURRENT_SEASON):
    return _load_json(PLAYER_INFO_FILE, season)


def dump_league_details(details, season=CURRENT_SEASON):
    _dump_json(LEAGUE_DETAILS_FILE, details, season)


def load_league_details(season=CURRENT_SEASON):
    return _load_json(LEAGUE_DETAILS_FILE, season)


def dump_managers(managers, season=CURRENT_SEASON):
    """Managers are generated from the league API, never hand-edited."""
    _dump_yaml(MANAGERS_FILE, managers, season)


def load_managers(season=CURRENT_SEASON):
    return _load_yaml(MANAGERS_FILE, season)


def dump_subs(subs, season=CURRENT_SEASON):
    _dump_yaml(SUBS_FILE, subs, season)


def load_subs(season=CURRENT_SEASON):
    return _load_yaml(SUBS_FILE, season) or {}


def dump_rosters(rosters, season=CURRENT_SEASON):
    np.save(season_dir(season) / ROSTERS_FILE, rosters)


def load_rosters(season=CURRENT_SEASON):
    return np.load(season_dir(season) / ROSTERS_FILE)


def stamp_fetch_time(season=CURRENT_SEASON):
    when = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    (season_dir(season) / FETCHED_AT_FILE).write_text(when)
    return when


def load_fetch_time(season=CURRENT_SEASON):
    path = season_dir(season) / FETCHED_AT_FILE
    return path.read_text().strip() if path.exists() else 'unknown'


def cache_exists(season=CURRENT_SEASON):
    return (season_dir(season) / PLAYER_INFO_FILE).exists()


def report_dir(season=CURRENT_SEASON):
    """Where reports and their chart images live, created on demand."""
    path = Path(__file__).resolve().parent.parent / 'reports' / season
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_report(text, filename, season=CURRENT_SEASON):
    path = report_dir(season) / filename
    path.write_text(text)
    return path
