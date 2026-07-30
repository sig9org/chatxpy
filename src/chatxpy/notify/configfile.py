"""Loads a Config from a config.ini file.

The config.ini file can hold several named profiles, e.g.:

    [default]
    WEBEX_DST=...

    [work]
    WEBEX_DST=...

For DEFAULT_PROFILE, keys in the file's top-level/global section (before
any "[section]" header) are used as a fallback if there is no explicit
"[default]" section. Any other requested profile must exist as an explicit
section, or load_config_file raises NotifyError.

Recognized keys (same names as the historical .env variables):

    WEBEX_TOKEN, WEBEX_DST
    MSTEAMS_DST
    SLACK_DST, SLACK_TOKEN, SLACK_CHANNEL
"""
from __future__ import annotations

import os
import platform

from . import Config, SlackConfig, TeamsConfig, WebexConfig
from .errors import NotifyError

# DEFAULT_PROFILE is the profile used when load_config_file is given an
# empty profile name.
DEFAULT_PROFILE = "default"

# _GLOBAL_SECTION holds keys written before any "[section]" header, mirroring
# gopkg.in/ini.v1's implicit DEFAULT section.
_GLOBAL_SECTION = "DEFAULT"


def _parse_ini(path: str) -> dict[str, dict[str, str]]:
    sections: dict[str, dict[str, str]] = {_GLOBAL_SECTION: {}}
    current = _GLOBAL_SECTION
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(("#", ";")):
                continue
            if line.startswith("[") and line.endswith("]"):
                current = line[1:-1].strip()
                sections.setdefault(current, {})
                continue
            if "=" in line:
                key, _, value = line.partition("=")
                sections[current][key.strip()] = value.strip()
    return sections


def _config_section(sections: dict[str, dict[str, str]], profile: str) -> dict[str, str]:
    """Picks the section holding the given profile's settings."""
    if not profile:
        profile = DEFAULT_PROFILE
    for name, values in sections.items():
        # The implicit global section is handled by the fallback below and
        # must not be mistaken for an explicit "[default]" section.
        if name == _GLOBAL_SECTION:
            continue
        if name.lower() == profile.lower():
            return values
    if profile.lower() == DEFAULT_PROFILE.lower():
        return sections.get(_GLOBAL_SECTION, {})
    raise NotifyError(f'profile "{profile}" not found')


def _clean_value(s: str) -> str:
    """Strips a single layer of matching surrounding quotes, as used for
    string values in the example config (e.g. WEBEX_TOKEN="...").
    """
    s = s.strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


def load_config_file(path: str, profile: str) -> Config:
    """Parses the INI file at path and returns the Config for the given
    profile (an INI section). An empty profile means DEFAULT_PROFILE.
    """
    try:
        sections = _parse_ini(path)
    except OSError as e:
        raise NotifyError(f"notify: parse config file {path}: {e}") from e

    try:
        sec = _config_section(sections, profile)
    except NotifyError as e:
        raise NotifyError(f"notify: config file {path}: {e}") from e

    return Config(
        webex=WebexConfig(
            token=_clean_value(sec.get("WEBEX_TOKEN", "")),
            dest=_clean_value(sec.get("WEBEX_DST", "")),
        ),
        teams=TeamsConfig(dest=_clean_value(sec.get("MSTEAMS_DST", ""))),
        slack=SlackConfig(
            dest=_clean_value(sec.get("SLACK_DST", "")),
            token=_clean_value(sec.get("SLACK_TOKEN", "")),
            channel=_clean_value(sec.get("SLACK_CHANNEL", "")),
        ),
    )


def default_config_path() -> str:
    """Resolves the config.ini path to use when none is given explicitly:

    1. config.ini in the current working directory, if present.
    2. Otherwise a per-user, OS-specific location:
       - Linux/macOS: ~/.config/chatxpy/config.ini
       - Windows:     %AppData%\\chatxpy\\config.ini

    The returned path is not guaranteed to exist; callers should check for
    its existence before loading.
    """
    candidate = os.path.join(os.getcwd(), "config.ini")
    if os.path.exists(candidate):
        return candidate
    return _user_config_path()


def _user_config_path() -> str:
    if platform.system() == "Windows":
        appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(appdata, "chatxpy", "config.ini")
    home = os.path.expanduser("~")
    return os.path.join(home, ".config", "chatxpy", "config.ini")
