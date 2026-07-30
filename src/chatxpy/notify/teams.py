"""Sends messages to Microsoft Teams via an incoming webhook, formatted as
an Adaptive Card (see https://adaptivecards.microsoft.com/).
"""
from __future__ import annotations

import json

from . import Message, TeamsConfig
from ._httpclient import post
from .attachment import format_attachment_line
from .errors import NotifyError


class TeamsSender:
    def __init__(self, cfg: TeamsConfig):
        self.cfg = cfg

    def name(self) -> str:
        return "teams"

    def _card(self, msg: Message) -> dict:
        body = []
        if msg.subject:
            body.append(
                {
                    "type": "TextBlock",
                    "text": msg.subject,
                    "weight": "Bolder",
                    "size": "Large",
                    "wrap": True,
                }
            )

        text_parts = []
        if msg.mentions:
            text_parts.append(" ".join(f"<at>{m.display_label()}</at>" for m in msg.mentions))
        if msg.body:
            if text_parts:
                text_parts.append("\n\n")
            text_parts.append(msg.body)
        if msg.attachments:
            if text_parts:
                text_parts.append("\n\n")
            text_parts.append("\n".join(format_attachment_line(a) for a in msg.attachments))
        text = "".join(text_parts)
        if text:
            body.append({"type": "TextBlock", "text": text, "wrap": True})

        card = {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "type": "AdaptiveCard",
            "version": "1.4",
            "body": body,
        }

        if msg.mentions:
            card["msteams"] = {
                "entities": [
                    {
                        "type": "mention",
                        "text": f"<at>{m.display_label()}</at>",
                        "mentioned": {"id": m.id, "name": m.display_label()},
                    }
                    for m in msg.mentions
                ]
            }

        return {
            "type": "message",
            "attachments": [
                {"contentType": "application/vnd.microsoft.card.adaptive", "content": card}
            ],
        }

    def send(self, msg: Message) -> None:
        if not self.cfg.dest:
            raise NotifyError("teams: MSTEAMS_DST is required")

        body = json.dumps(self._card(msg)).encode("utf-8")
        post(self.cfg.dest, body, {"Content-Type": "application/json"}, tool="teams")
