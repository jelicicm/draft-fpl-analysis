"""Blog plumbing. No network: a fake client records what would be sent."""
from datetime import date

import pytest

from draft_fpl_analysis import publish


class FakeClient:
    """Stands in for MataroaClient, recording calls instead of sending them."""

    def __init__(self, existing=None):
        self.existing = existing or []
        self.created = []
        self.updated = []

    def list_posts(self):
        return self.existing

    def find_by_title(self, title):
        return next((p for p in self.existing if p.get('title') == title), None)

    def create_post(self, title, body, published_at=None):
        self.created.append({'title': title, 'body': body,
                             'published_at': published_at})
        return {'ok': True, 'slug': 'gw01-analiza',
                'url': 'https://example.test/gw01-analiza'}

    def update_post(self, slug, title=None, body=None, published_at=None):
        self.updated.append({'slug': slug, 'title': title, 'body': body,
                             'published_at': published_at})
        return {'ok': True, 'slug': slug,
                'url': f'https://example.test/{slug}'}


class TestTitle:
    def test_zero_padded(self):
        assert publish.post_title(1) == 'GW01 analiza'
        assert publish.post_title(9) == 'GW09 analiza'

    def test_two_digit_gw_unpadded(self):
        assert publish.post_title(38) == 'GW38 analiza'

    def test_template_is_configurable(self, monkeypatch):
        monkeypatch.setenv('DFPL_POST_TITLE', 'GW{gw:02d} 26/27 analiza')
        assert publish.post_title(2) == 'GW02 26/27 analiza'


class TestCredentials:
    def test_reads_export_lines(self, tmp_path):
        env = tmp_path / '.env'
        env.write_text('export MATAROA_API_ENDPOINT=https://x.test/api/\n'
                       'export MATAROA_API_KEY=secret123\n')
        endpoint, key = publish.load_credentials(env)
        assert endpoint == 'https://x.test/api/'
        assert key == 'secret123'

    def test_endpoint_always_ends_with_slash(self, tmp_path):
        env = tmp_path / '.env'
        env.write_text('MATAROA_API_ENDPOINT=https://x.test/api\n'
                       'MATAROA_API_KEY=k\n')
        assert publish.load_credentials(env)[0] == 'https://x.test/api/'

    def test_strips_quotes(self, tmp_path):
        env = tmp_path / '.env'
        env.write_text('MATAROA_API_KEY="quoted"\n'
                       'MATAROA_API_ENDPOINT=https://x.test/api/\n')
        assert publish.load_credentials(env)[1] == 'quoted'

    def test_environment_wins_over_file(self, tmp_path, monkeypatch):
        monkeypatch.setenv('MATAROA_API_ENDPOINT', 'https://env.test/api/')
        monkeypatch.setenv('MATAROA_API_KEY', 'from-env')
        env = tmp_path / '.env'
        env.write_text('MATAROA_API_ENDPOINT=https://file.test/api/\n'
                       'MATAROA_API_KEY=from-file\n')
        assert publish.load_credentials(env) == ('https://env.test/api/', 'from-env')

    def test_missing_credentials_raise(self, tmp_path, monkeypatch):
        monkeypatch.delenv('MATAROA_API_ENDPOINT', raising=False)
        monkeypatch.delenv('MATAROA_API_KEY', raising=False)
        with pytest.raises(publish.PublishError, match='Missing'):
            publish.load_credentials(tmp_path / 'absent.env')


class TestUpsert:
    def test_creates_when_absent(self):
        client = FakeClient()
        result = publish.upsert_report('# body', 1, client=client)
        assert result['action'] == 'created'
        assert client.created[0]['title'] == 'GW01 analiza'
        assert not client.updated

    def test_updates_when_title_exists(self):
        client = FakeClient([{'title': 'GW01 analiza', 'slug': 'gw01-analiza'}])
        result = publish.upsert_report('# new body', 1, client=client)
        assert result['action'] == 'updated'
        assert client.updated[0]['slug'] == 'gw01-analiza'
        assert client.updated[0]['body'] == '# new body'
        assert not client.created

    def test_draft_by_default(self):
        """Nothing goes live without an explicit publish."""
        client = FakeClient()
        result = publish.upsert_report('# body', 1, client=client)
        assert client.created[0]['published_at'] is None
        assert result['published'] is False

    def test_publish_sets_todays_date(self):
        client = FakeClient()
        result = publish.upsert_report('# body', 1, client=client, publish=True,
                                       today=date(2026, 8, 25))
        assert client.created[0]['published_at'] == '2026-08-25'
        assert result['published'] is True

    def test_rerun_does_not_duplicate(self):
        """Regenerating the same gameweek reuses the existing post."""
        client = FakeClient()
        publish.upsert_report('# v1', 1, client=client)
        client.existing = [{'title': 'GW01 analiza', 'slug': 'gw01-analiza'}]
        publish.upsert_report('# v2', 1, client=client)
        assert len(client.created) == 1
        assert len(client.updated) == 1

    def test_different_gameweeks_are_separate_posts(self):
        client = FakeClient([{'title': 'GW01 analiza', 'slug': 'gw01-analiza'}])
        result = publish.upsert_report('# body', 2, client=client)
        assert result['action'] == 'created'
        assert client.created[0]['title'] == 'GW02 analiza'
