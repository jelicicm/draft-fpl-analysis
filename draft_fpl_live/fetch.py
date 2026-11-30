"""HTTP access to the Draft FPL API. One function per endpoint, no logic.

Every response is returned as parsed JSON, untouched; scoring.py owns
all interpretation.
"""
import requests

import draft_fpl_config as config

BASE = 'https://draft.premierleague.com/api'
TIMEOUT = 15


class Client:
    def __init__(self, session=None, league_id=None):
        self.session = session or requests.Session()
        self._league_id = league_id

    @property
    def league_id(self):
        """Resolved on first use, so the app can start before it's needed."""
        if self._league_id is None:
            self._league_id = config.league_id()
        return self._league_id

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
