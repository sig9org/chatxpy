"""chatxpy sends a single Markdown-formatted notification (subject, body,
mentions, attachments) to Cisco Webex, Microsoft Teams, and Slack at once.

Usable as a standalone CLI tool (`chatxpy`) or as a library via the
`chatxpy.notify` package.
"""
from .cli import main

__all__ = ["main"]
