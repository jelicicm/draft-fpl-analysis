"""Mataroa blog publishing.

Credentials come from mataroa.env (gitignored). Posts are created as
drafts unless publishing is explicitly requested, and re-posting the same
gameweek updates the existing post rather than creating a duplicate.
"""
import os
import re
from datetime import date
from pathlib import Path

import requests

ENV_FILE = Path(__file__).resolve().parent.parent / 'mataroa.env'

TITLE_TEMPLATE = 'GW{gw:02d} analiza'
TIMEOUT = 30


class PublishError(RuntimeError):
    """Raised when the blog API cannot be reached or rejects a request."""


def load_credentials(env_file=ENV_FILE):
    """Read the endpoint and API key from the env file, or the environment.

    Values already exported in the shell win, so the file is only a
    convenience for local runs.
    """
    endpoint = os.environ.get('MATAROA_API_ENDPOINT')
    key = os.environ.get('MATAROA_API_KEY')

    if (not endpoint or not key) and env_file.exists():
        pattern = re.compile(r'^\s*(?:export\s+)?(\w+)\s*=\s*(.*?)\s*$')
        for line in env_file.read_text().splitlines():
            match = pattern.match(line)
            if not match:
                continue
            name, value = match.group(1), match.group(2).strip('\'"')
            if name == 'MATAROA_API_ENDPOINT' and not endpoint:
                endpoint = value
            elif name == 'MATAROA_API_KEY' and not key:
                key = value

    if not endpoint or not key:
        raise PublishError(
            f'Missing MATAROA_API_ENDPOINT or MATAROA_API_KEY. '
            f'Set them in the environment or in {env_file}.'
        )
    return endpoint.rstrip('/') + '/', key


def post_title(gw):
    return TITLE_TEMPLATE.format(gw=gw)


class MataroaClient:
    def __init__(self, endpoint=None, api_key=None):
        if endpoint is None or api_key is None:
            endpoint, api_key = load_credentials()
        self.endpoint = endpoint
        self.session = requests.Session()
        self.session.headers['Authorization'] = f'Bearer {api_key}'

    def _url(self, *parts):
        return self.endpoint + ''.join(f'{p}/' for p in parts)

    def _request(self, method, url, **kwargs):
        try:
            response = self.session.request(method, url, timeout=TIMEOUT, **kwargs)
        except requests.RequestException as exc:
            raise PublishError(f'Could not reach the blog API: {exc}') from exc

        if response.status_code >= 400:
            raise PublishError(
                f'{method} {url} failed with HTTP {response.status_code}: '
                f'{response.text[:300]}'
            )

        payload = response.json()
        if not payload.get('ok', False):
            raise PublishError(f'The blog API rejected the request: {payload}')
        return payload

    def list_posts(self):
        return self._request('GET', self._url('posts'))['post_list']

    def find_by_title(self, title):
        """Return the existing post with this exact title, if there is one."""
        return next((p for p in self.list_posts() if p.get('title') == title), None)

    def create_post(self, title, body, published_at=None):
        payload = {'title': title, 'body': body}
        if published_at:
            payload['published_at'] = published_at
        return self._request('POST', self._url('posts'), json=payload)

    def update_post(self, slug, title=None, body=None, published_at=None):
        payload = {}
        if title is not None:
            payload['title'] = title
        if body is not None:
            payload['body'] = body
        if published_at is not None:
            payload['published_at'] = published_at
        return self._request('PATCH', self._url('posts', slug), json=payload)


def upsert_report(markdown, gw, publish=False, client=None, today=None):
    """Create or update the post for one gameweek.

    Without `publish` the post is left as a draft: Mataroa treats a post
    with no published_at as unpublished, so nothing goes live by accident.
    """
    client = client or MataroaClient()
    title = post_title(gw)
    published_at = (today or date.today()).isoformat() if publish else None

    existing = client.find_by_title(title)
    if existing:
        result = client.update_post(existing['slug'], body=markdown,
                                    published_at=published_at)
        action = 'updated'
    else:
        result = client.create_post(title, markdown, published_at=published_at)
        action = 'created'

    return {
        'action': action,
        'title': title,
        'slug': result.get('slug'),
        'url': result.get('url'),
        'published': bool(published_at),
    }
