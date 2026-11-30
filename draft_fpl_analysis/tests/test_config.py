"""Settings come from the environment first, then the .env file."""
import pytest

import draft_fpl_config as config


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    path = tmp_path / '.env'
    monkeypatch.setenv('DFPL_ENV_FILE', str(path))
    return path


def test_reads_file_skipping_comments_and_quotes(env_file):
    env_file.write_text('# DFPL_LEAGUE_ID=1\nexport DFPL_LEAGUE_ID="42"\n')
    assert config.league_id() == 42


def test_environment_wins_over_file(env_file, monkeypatch):
    env_file.write_text('DFPL_SEASON=2526\n')
    monkeypatch.setenv('DFPL_SEASON', '2728')
    assert config.season() == '2728'


def test_blank_value_falls_back_to_default(env_file):
    env_file.write_text('DFPL_TIMEZONE=\n')
    assert config.timezone() == config.DEFAULT_TIMEZONE


def test_missing_league_id_names_the_setting(env_file):
    with pytest.raises(config.ConfigError, match='DFPL_LEAGUE_ID'):
        config.league_id()


def test_non_numeric_league_id_rejected(env_file):
    env_file.write_text('DFPL_LEAGUE_ID=abc\n')
    with pytest.raises(config.ConfigError, match='number'):
        config.league_id()
