"""League-specific settings shared by both apps.

Values come from the environment first, then from a `.env` file at the
repository root (see `.env.example`). Nothing league-specific is
hard-coded anywhere else, so the code can be shared without private data.

DFPL_ENV_FILE points at a different file; the test suite uses it to
ignore a developer's real `.env`.
"""
import os
import re
from pathlib import Path

DEFAULT_ENV_FILE = Path(__file__).resolve().parent.parent / '.env'

DEFAULT_SEASON = '2627'
DEFAULT_TIMEZONE = 'Europe/London'

_LINE = re.compile(r'^\s*(?:export\s+)?(\w+)\s*=\s*(.*?)\s*$')


class ConfigError(RuntimeError):
    """Raised when a required setting is missing or malformed."""


def env_file():
    return Path(os.environ.get('DFPL_ENV_FILE') or DEFAULT_ENV_FILE)


def read_env_file(path):
    """Parse KEY=value lines (optionally prefixed with `export`)."""
    path = Path(path)
    if not path.is_file():
        return {}
    values = {}
    for line in path.read_text().splitlines():
        if line.lstrip().startswith('#'):
            continue
        match = _LINE.match(line)
        if match:
            values[match.group(1)] = match.group(2).strip('\'"')
    return values


def get(name, default=None, path=None):
    """A setting from the environment, else the env file, else `default`.

    Empty values count as unset, so blank entries copied from
    `.env.example` fall back to the default.
    """
    value = os.environ.get(name) or read_env_file(path or env_file()).get(name)
    return value or default


def require(name, path=None):
    value = get(name, path=path)
    if not value:
        raise ConfigError(
            f'{name} is not set. Export it or add it to {path or env_file()} '
            f'(see .env.example).'
        )
    return value


def league_id():
    value = require('DFPL_LEAGUE_ID')
    try:
        return int(value)
    except ValueError:
        raise ConfigError(f'DFPL_LEAGUE_ID must be a number, got {value!r}.') from None


def season():
    return get('DFPL_SEASON', DEFAULT_SEASON)


def timezone():
    return get('DFPL_TIMEZONE', DEFAULT_TIMEZONE)
