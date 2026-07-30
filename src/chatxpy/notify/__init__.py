"""notify sends Markdown-formatted messages to chat tools (Cisco Webex,
Microsoft Teams, Slack). It can be used as a library, or driven by the
chatxpy CLI.
"""
from __future__ import annotations

import dataclasses
import os
from typing import Optional

from chatxpy import debugx

from .errors import NoRecipientsError, NotifyError

__all__ = [
    "NotifyError",
    "NoRecipientsError",
    "Mention",
    "parse_mention",
    "Message",
    "WebexConfig",
    "TeamsConfig",
    "SlackConfig",
    "Config",
    "config_from_env",
    "senders",
    "Result",
    "Dispatcher",
]


@dataclasses.dataclass
class Mention:
    """Identifies a single user to mention in a message.

    id is the native identifier expected by the target tool (a Slack user
    ID such as "U0123456", a Webex person email address, or for Teams a
    Microsoft Entra object ID or user principal name/email). label is the
    display name shown in the message text; if empty, id is shown instead.
    """

    id: str
    label: str = ""

    def display_label(self) -> str:
        return self.label if self.label else self.id


def parse_mention(raw: str) -> Mention:
    """Parses a single "-mention" value in the form "id" or "id:label"."""
    raw = raw.strip()
    if not raw:
        raise ValueError("notify: empty mention")
    id_part, _, label_part = raw.partition(":")
    id_part = id_part.strip()
    if not id_part:
        raise ValueError(f"notify: invalid mention {raw!r}")
    return Mention(id=id_part, label=label_part.strip())


@dataclasses.dataclass
class Message:
    """A single notification to deliver to one or more chat tools."""

    subject: str = ""
    body: str = ""
    mentions: list[Mention] = dataclasses.field(default_factory=list)
    attachments: list[str] = dataclasses.field(default_factory=list)

    def validate(self) -> None:
        if not self.subject.strip() and not self.body.strip():
            raise ValueError("notify: message has neither subject nor body")


@dataclasses.dataclass
class WebexConfig:
    """Configures the Webex sender. Enabled when dest is set."""

    token: str = ""
    dest: str = ""


@dataclasses.dataclass
class TeamsConfig:
    """Configures the Microsoft Teams sender. Enabled when dest is set."""

    dest: str = ""


@dataclasses.dataclass
class SlackConfig:
    """Configures the Slack sender. Enabled when dest is set."""

    dest: str = ""
    token: str = ""
    channel: str = ""


@dataclasses.dataclass
class Config:
    """Aggregates the settings for every supported chat tool. A tool is
    enabled simply by giving it a destination (dest); an empty dest means
    the tool is disabled and its other fields are ignored.
    """

    webex: WebexConfig = dataclasses.field(default_factory=WebexConfig)
    teams: TeamsConfig = dataclasses.field(default_factory=TeamsConfig)
    slack: SlackConfig = dataclasses.field(default_factory=SlackConfig)


def config_from_env(env: Optional[dict] = None) -> Config:
    """Builds a Config by reading environment variables. Prefer
    notify.configfile.load_config_file for config.ini-based settings; this
    is for callers that keep settings in the process environment instead.

    Recognized variables: WEBEX_TOKEN, WEBEX_DST, MSTEAMS_DST, SLACK_DST,
    SLACK_TOKEN, SLACK_CHANNEL.
    """
    env = env if env is not None else os.environ
    return Config(
        webex=WebexConfig(token=env.get("WEBEX_TOKEN", ""), dest=env.get("WEBEX_DST", "")),
        teams=TeamsConfig(dest=env.get("MSTEAMS_DST", "")),
        slack=SlackConfig(
            dest=env.get("SLACK_DST", ""),
            token=env.get("SLACK_TOKEN", ""),
            channel=env.get("SLACK_CHANNEL", ""),
        ),
    )


def senders(cfg: Config) -> list:
    """Returns a Sender for every chat tool in cfg that has a destination
    configured, in a deterministic order (Webex, Teams, Slack).
    """
    from .slack import SlackSender
    from .teams import TeamsSender
    from .webex import WebexSender

    out = []
    if cfg.webex.dest.strip():
        out.append(WebexSender(cfg.webex))
    if cfg.teams.dest.strip():
        out.append(TeamsSender(cfg.teams))
    if cfg.slack.dest.strip():
        out.append(SlackSender(cfg.slack))
    return out


@dataclasses.dataclass
class Result:
    """The outcome of sending a Message through a single sender."""

    tool: str
    error: Optional[Exception] = None


class Dispatcher:
    """Sends messages to every enabled chat tool."""

    def __init__(self, cfg: Config):
        self._senders = senders(cfg)

    def send(self, msg: Message) -> list[Result]:
        """Delivers msg to every enabled chat tool and returns one Result
        per tool. Raises NoRecipientsError if no tool is enabled.
        """
        if not self._senders:
            raise NoRecipientsError()
        msg.validate()

        results = []
        for s in self._senders:
            debugx.printf("sending message to %s", s.name())
            try:
                s.send(msg)
            except Exception as e:  # noqa: BLE001 - reported per-tool, not raised
                debugx.printf("%s: send failed: %s", s.name(), e)
                results.append(Result(tool=s.name(), error=e))
            else:
                debugx.printf("%s: sent", s.name())
                results.append(Result(tool=s.name(), error=None))
        return results
