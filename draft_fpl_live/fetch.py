"""HTTP access to the Draft FPL API. One function per endpoint, no logic.

Every response is returned as parsed JSON, untouched; scoring.py owns
all interpretation.
"""
import requests

BASE = 'https://draft.premierleague.com/api'
LEAGUE_ID = 958
TIMEOUT = 15


class Client:
    def __init__(self, session=None, league_id=LEAGUE_ID):
        self.session = session or requests.Session()
        self.league_id = league_id

    def _get(self, path):
        response = self.session.get(f'{BASE}/{path}', timeout=TIMEOUT)
        response.raise_for_status()
        return response.json()

    def game(self):
        return self._get('game')

    def bootstrap(self):
        return self._get('bootstrap-static')

    def league(self):
        return self._get(f'league/{self.league_id}/details')

    def live(self, gw):
        return self._get(f'event/{gw}/live')

    def picks(self, entry_id, gw):
        return self._get(f'entry/{entry_id}/event/{gw}')

    def all_picks(self, league, gw):
        """{entry_id: picks response} for every team in the league."""
        return {e['entry_id']: self.picks(e['entry_id'], gw)
                for e in league['league_entries']}
