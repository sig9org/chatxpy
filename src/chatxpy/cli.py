"""Command-line entry point: sends a Markdown-formatted message to every
chat tool enabled in config.ini (Cisco Webex, Microsoft Teams, Slack).
"""
from __future__ import annotations

import argparse
import os
import sys
from typing import TextIO

from . import debugx, selfupdate, version
from .notify import Config, Dispatcher, Message, NoRecipientsError, parse_mention
from .notify import configfile


class _ArgError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # noqa: D102 - argparse override
        raise _ArgError(message)


class _CommaSeparatedAppend(argparse.Action):
    """Collects repeated "-flag a -flag b" uses as well as comma-separated
    "-flag a,b" values into a single list.
    """

    def __call__(self, parser, namespace, values, option_string=None):
        items = getattr(namespace, self.dest) or []
        for part in values.split(","):
            part = part.strip()
            if part:
                items.append(part)
        setattr(namespace, self.dest, items)


# FLAG_HELPS documents one logical option (its short and/or long flag names
# together) for print_usage.
FLAG_HELPS = [
    (["u", "update"], "", "Update chatxpy to the latest release"),
    (["v", "version"], "", "Show version information"),
    (["h", "help"], "", "Show usage information"),
    (["debug"], "", "Print verbose debug output"),
    (
        ["config"],
        "string",
        "Path to the config.ini file with chat tool credentials (default: config.ini "
        "in the current directory, falling back to the per-user config directory)",
    ),
    (["p", "profile"], "string", 'Profile (config.ini section) to use (default: "default")'),
    (["s", "subject"], "string", "Message subject/title"),
    (["b", "body"], "string", "Message body, formatted as Markdown"),
    (
        ["m", "mention"],
        "value",
        'User to mention, as "id" or "id:label" (repeatable, or comma-separated)',
    ),
    (["a", "attach"], "value", "File path or URL to attach (repeatable, or comma-separated)"),
]


def build_parser() -> _Parser:
    p = _Parser(prog=version.NAME, add_help=False, allow_abbrev=False)
    p.add_argument("-u", "-update", dest="update", action="store_true", default=False)
    p.add_argument("-v", "-version", dest="show_version", action="store_true", default=False)
    p.add_argument("-h", "-help", dest="show_help", action="store_true", default=False)
    p.add_argument("-debug", dest="debug", action="store_true", default=False)
    p.add_argument("-config", dest="config_file", default="")
    p.add_argument("-p", "-profile", dest="profile", default="")
    p.add_argument("-s", "-subject", dest="subject", default="")
    p.add_argument("-b", "-body", dest="body", default="")
    p.add_argument("-m", "-mention", dest="mentions", action=_CommaSeparatedAppend, default=[])
    p.add_argument("-a", "-attach", dest="attachments", action=_CommaSeparatedAppend, default=[])
    return p


def print_usage(out: TextIO) -> None:
    print(version.version_string(), file=out)
    print(file=out)
    print(f"Usage: {version.NAME} [options]", file=out)
    print(file=out)
    print("Sends a Markdown-formatted message to every chat tool enabled in", file=out)
    print("config.ini (Cisco Webex, Microsoft Teams, Slack).", file=out)
    print(file=out)
    print("Options:", file=out)
    for names, placeholder, usage in FLAG_HELPS:
        head = "  -" + ", -".join(names)
        if placeholder:
            head += " " + placeholder
        print(head, file=out)
        print(f"    \t{usage}", file=out)
    print(file=out)
    print(
        f'Example:\n  {version.NAME} -subject "Deploy done" -body "**v1.2.3** shipped" '
        f"-mention U0123456",
        file=out,
    )


def main() -> None:
    sys.exit(run(sys.argv[1:], sys.stdout, sys.stderr))


def run(args: list[str], stdout: TextIO, stderr: TextIO) -> int:
    parser = build_parser()
    try:
        ns = parser.parse_args(args)
    except _ArgError as e:
        print(f"error: {e}", file=stderr)
        print(file=stderr)
        print_usage(stderr)
        return 2

    debugx.enable(ns.debug)
    debugx.writer = stdout

    if ns.show_help:
        print_usage(stdout)
        return 0
    if ns.show_version:
        print(version.version_string(), file=stdout)
        return 0

    if ns.update:
        return _do_update(stdout, stderr)

    return _do_send(ns, stdout, stderr)


def _do_update(stdout: TextIO, stderr: TextIO) -> int:
    try:
        msg = selfupdate.update(version.VERSION)
    except selfupdate.SelfUpdateError as e:
        print(f"error: {e}", file=stderr)
        return 1
    print(msg, file=stdout)
    return 0


def _load_config(path: str, profile: str, stderr: TextIO) -> Config:
    """Resolves and loads the config.ini file to use. A missing config file
    is not an error: it simply leaves every chat tool disabled.
    """
    if not path:
        path = configfile.default_config_path()

    if not os.path.exists(path):
        debugx.printf("config file %s not found; no chat tool will be enabled", path)
        return Config()

    return configfile.load_config_file(path, profile)


def _do_send(ns: argparse.Namespace, stdout: TextIO, stderr: TextIO) -> int:
    try:
        cfg = _load_config(ns.config_file, ns.profile, stderr)
    except Exception as e:
        print(f"error: {e}", file=stderr)
        return 1

    debugx.printf(
        "webex enabled=%s teams enabled=%s slack enabled=%s",
        bool(cfg.webex.dest),
        bool(cfg.teams.dest),
        bool(cfg.slack.dest),
    )

    msg = Message(subject=ns.subject, body=ns.body, attachments=list(ns.attachments))
    for raw in ns.mentions:
        try:
            msg.mentions.append(parse_mention(raw))
        except ValueError as e:
            print(f"error: {e}", file=stderr)
            return 2

    try:
        msg.validate()
    except ValueError as e:
        print(f"error: {e}", file=stderr)
        print(file=stderr)
        print_usage(stderr)
        return 2

    dispatcher = Dispatcher(cfg)
    try:
        results = dispatcher.send(msg)
    except NoRecipientsError as e:
        print(f"error: {e}", file=stderr)
        return 1

    exit_code = 0
    for r in results:
        if r.error is not None:
            print(f"{r.tool}: {r.error}", file=stderr)
            exit_code = 1
        else:
            print(f"{r.tool}: sent", file=stdout)
    return exit_code
