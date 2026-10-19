"""Capture real API responses as test fixtures (run by hand, needs network).

    python -m draft_fpl_live.tests.capture 1 2 3 4 5 6 7

Writes tests/fixtures/gw{N}.json per gameweek, trimmed to the fields
scoring.py reads so the files stay small enough to commit.
"""
import json
import sys
from pathlib import Path

from draft_fpl_live.fetch import Client

FIXTURES = Path(__file__).parent / 'fixtures'


def trim_bootstrap(bootstrap):
    return {
        'elements': [{k: e[k] for k in ('id', 'web_name', 'element_type', 'team')}
                     for e in bootstrap['elements']],
        'teams': [{k: t[k] for k in ('id', 'name', 'short_name')} for t in bootstrap['teams']],
        'settings': {'squad': bootstrap['settings']['squad']},
    }


def trim_live(live, keep_ids):
    return {
        'elements': {k: v for k, v in live['elements'].items() if int(k) in keep_ids},
        'fixtures': live['fixtures'],
    }


def capture(client, gw, bootstrap, league):
    picks = client.all_picks(league, gw)
    rostered = {p['element'] for team in picks.values() for p in team['picks']}
    live = client.live(gw)
    bundle = {
        'gw': gw,
        'game': client.game(),
        'bootstrap': trim_bootstrap(bootstrap),
        'league': league,
        'live': trim_live(live, rostered),
        'picks': picks,
    }
    path = FIXTURES / f'gw{gw}.json'
    path.write_text(json.dumps(bundle, separators=(',', ':')))
    print(f'{path.name}: {path.stat().st_size // 1024} KB')


def main():
    client = Client()
    bootstrap, league = client.bootstrap(), client.league()
    FIXTURES.mkdir(exist_ok=True)
    for gw in map(int, sys.argv[1:]):
        capture(client, gw, bootstrap, league)


if __name__ == '__main__':
    main()
