import os

import pytest

from chatxpy.notify import configfile
from chatxpy.notify.errors import NotifyError

CONFIG = """
[default]
MSTEAMS_DST="https://example.invalid/default"

[work]
WEBEX_TOKEN="tok"
WEBEX_DST="room"
"""


def test_load_config_file_default_profile(tmp_path):
    p = tmp_path / "config.ini"
    p.write_text(CONFIG)
    cfg = configfile.load_config_file(str(p), "")
    assert cfg.teams.dest == "https://example.invalid/default"


def test_load_config_file_named_profile_case_insensitive(tmp_path):
    p = tmp_path / "config.ini"
    p.write_text(CONFIG)
    cfg = configfile.load_config_file(str(p), "WORK")
    assert cfg.webex.token == "tok"
    assert cfg.webex.dest == "room"


def test_load_config_file_unknown_profile_raises(tmp_path):
    p = tmp_path / "config.ini"
    p.write_text(CONFIG)
    with pytest.raises(NotifyError):
        configfile.load_config_file(str(p), "missing")


def test_load_config_file_global_keys_used_as_default_fallback(tmp_path):
    p = tmp_path / "config.ini"
    p.write_text('SLACK_DST="https://example.invalid/global"\n')
    cfg = configfile.load_config_file(str(p), "default")
    assert cfg.slack.dest == "https://example.invalid/global"


def test_load_config_file_explicit_default_section_wins_over_global(tmp_path):
    p = tmp_path / "config.ini"
    p.write_text(
        'SLACK_DST="https://example.invalid/global"\n'
        "\n[default]\n"
        'SLACK_DST="https://example.invalid/explicit"\n'
    )
    cfg = configfile.load_config_file(str(p), "")
    assert cfg.slack.dest == "https://example.invalid/explicit"


def test_default_config_path_prefers_cwd(tmp_path, monkeypatch):
    (tmp_path / "config.ini").write_text("")
    monkeypatch.chdir(tmp_path)
    assert configfile.default_config_path() == str(tmp_path / "config.ini")


def test_default_config_path_falls_back_to_user_dir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("APPDATA", raising=False)
    path = configfile.default_config_path()
    assert path.endswith(os.path.join(".config", "chatxpy", "config.ini"))
