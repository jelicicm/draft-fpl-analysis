"""Capture real API responses as test fixtures (run by hand, needs network).

    python -m draft_fpl_live.tests.capture 1 2 3 4 5 6 7

Writes tests/fixtures/gw{N}.json per gameweek, trimmed to the fields
scoring.py reads so the files stay small enough to commit, and
anonymized so no real league, manager or team can be identified.

    python -m draft_fpl_live.tests.capture --anonymize-existing

re-anonymizes fixtures already on disk.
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


FAKE_TEAMS = ['Alpha FC', 'Bravo United', 'Charlie City', 'Delta Rovers',
              'Echo Athletic', 'Foxtrot Town', 'Golf Wanderers', 'Hotel Albion',
              'India Rangers', 'Juliet Villa', 'Kilo Palace', 'Lima Forest',
              'Mike Hotspur', 'November County', 'Oscar Orient', 'Papa Argyle']


def anonymize(bundle):
    """Replace league, manager and team identity with stable fakes.

    Entry IDs are swapped too: the real ones lead straight back to the
    managers through the public API. Teams are numbered by real entry ID,
    so every gameweek of one capture maps to the same fakes.
    """
    league = bundle['league']
    entries = sorted(league['league_entries'], key=lambda e: e['entry_id'])
    entry_ids = {e['entry_id']: 101 + i for i, e in enumerate(entries)}
    league_entries = {e['id']: 201 + i for i, e in enumerate(entries)}

    for i, e in enumerate(entries):
        letter = chr(ord('A') + i)
        e.update(entry_id=entry_ids[e['entry_id']], id=league_entries[e['id']],
                 entry_name=FAKE_TEAMS[i], player_first_name='Manager',
                 player_last_name=letter, short_name=f'M{letter}')

    info = league['league']
    info.update(id=1, name='Example Draft', draft_tz_show='Europe/London',
                admin_entry=entry_ids.get(info.get('admin_entry'), 101))
    for draft in info.get('drafts', []):
        draft.update(id=1, league=1)

    for m in league['matches']:
        for key in ('league_entry_1', 'league_entry_2', 'winning_league_entry'):
            if m.get(key) is not None:
                m[key] = league_entries[m[key]]
    for row in league['standings']:
        row['league_entry'] = league_entries[row['league_entry']]

    bundle['picks'] = {str(entry_ids[int(k)]): v for k, v in bundle['picks'].items()}
    return bundle


def write(path, bundle):
    path.write_text(json.dumps(bundle, separators=(',', ':')))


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
    write(path, anonymize(bundle))
    print(f'{path.name}: {path.stat().st_size // 1024} KB')


def main():
    if sys.argv[1:] == ['--anonymize-existing']:
        for path in sorted(FIXTURES.glob('gw*.json')):
            write(path, anonymize(json.loads(path.read_text())))
        return

    client = Client()
    bootstrap, league = client.bootstrap(), client.league()
    FIXTURES.mkdir(exist_ok=True)
    for gw in map(int, sys.argv[1:]):
        capture(client, gw, bootstrap, league)


if __name__ == '__main__':
    main()
