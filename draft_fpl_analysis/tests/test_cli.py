"""CLI gating for scheduled runs. Nothing here touches the network."""
import pytest

from draft_fpl_analysis import api, main


def run(monkeypatch, argv, *, gw, finished, cached_gw, fetched):
    """Run main() with the API and cache stubbed, recording whether it fetched."""
    monkeypatch.setattr(api, 'fetch_game_status', lambda: {
        'current_gw': gw, 'finished': finished,
        'waivers_processed': finished, 'next_gw': gw + 1})
    monkeypatch.setattr(main, '_cached_current_gw', lambda: cached_gw)
    monkeypatch.setattr(api, 'fetch_all', lambda: fetched.append(True))
    monkeypatch.setattr('sys.argv', ['dfpl'] + argv)
    try:
        return main.main()
    except SystemExit as exc:
        return exc.code


class TestIfSettled:
    """A 10-minute cron loop must fetch exactly once per gameweek."""

    def test_skips_when_not_settled(self, monkeypatch):
        fetched = []
        code = run(monkeypatch, ['--fetch', '--if-settled'],
                   gw=1, finished=False, cached_gw=0, fetched=fetched)
        assert fetched == []
        assert code == 1

    def test_skips_when_already_cached(self, monkeypatch):
        """The guard that stops a loop refetching forever."""
        fetched = []
        code = run(monkeypatch, ['--fetch', '--if-settled'],
                   gw=1, finished=True, cached_gw=1, fetched=fetched)
        assert fetched == []
        assert code == 1

    def test_fetches_when_settled_and_stale(self, monkeypatch):
        fetched = []
        run(monkeypatch, ['--fetch', '--if-settled'],
            gw=1, finished=True, cached_gw=0, fetched=fetched)
        assert fetched == [True]

    def test_fetches_when_a_new_gameweek_settles(self, monkeypatch):
        fetched = []
        run(monkeypatch, ['--fetch', '--if-settled'],
            gw=5, finished=True, cached_gw=4, fetched=fetched)
        assert fetched == [True]


class TestCheck:
    def test_exit_one_when_unsettled(self, monkeypatch):
        code = run(monkeypatch, ['--check'],
                   gw=1, finished=False, cached_gw=0, fetched=[])
        assert code == 1

    def test_exit_zero_when_settled(self, monkeypatch):
        code = run(monkeypatch, ['--check'],
                   gw=1, finished=True, cached_gw=1, fetched=[])
        assert code == 0

    def test_check_does_not_fetch(self, monkeypatch):
        fetched = []
        run(monkeypatch, ['--check'], gw=1, finished=True,
            cached_gw=0, fetched=fetched)
        assert fetched == []


class TestArgumentGuards:
    def test_publish_requires_post(self, monkeypatch):
        code = run(monkeypatch, ['--publish'],
                   gw=1, finished=True, cached_gw=1, fetched=[])
        assert code == 2  # argparse usage error
