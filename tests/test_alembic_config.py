from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

ROOT = Path(__file__).resolve().parents[1]


def _script_directory():
    return ScriptDirectory.from_config(Config(str(ROOT / 'alembic.ini')))


def test_alembic_has_single_head():
    assert len(_script_directory().get_heads()) == 1


def test_alembic_ini_has_no_hardcoded_credentials():
    text = (ROOT / 'alembic.ini').read_text()
    assert 'sqlalchemy.url' not in text
    assert 'postgresql' not in text


def test_database_url_selects_environment(monkeypatch):
    from database import get_database_url
    monkeypatch.setenv('DATABASE_USERNAME', 'u')
    monkeypatch.setenv('DATABASE_PASSWORD', 'p@ss')
    assert get_database_url('dev').database == 'cortlandstandard_dev'
    assert get_database_url('production').database == 'cortlandstandard'
    try:
        get_database_url('staging')
    except ValueError:
        return
    raise AssertionError('unknown environment accepted')
