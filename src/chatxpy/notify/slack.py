"""Sends messages to Slack via an incoming webhook, and optionally uploads
local file attachments through Slack's Web API three-step external upload
flow (https://api.slack.com/messaging/files#uploading_files).
"""
from __future__ import annotations

import json
import urllib.parse

from . import Message, SlackConfig
from ._httpclient import build_multipart, post, post_and_read
from .attachment import format_attachment_line, is_url, read_local_attachment
from .errors import NotifyError

SLACK_API_BASE = "https://slack.com/api"


def _slack_text(msg: Message, attachment_lines: list[str]) -> str:
    parts = []
    if msg.subject:
        parts.append(f"*{msg.subject}*\n\n")
    if msg.mentions:
        parts.append(" ".join(f"<@{m.id}>" for m in msg.mentions))
        parts.append("\n\n")
    if msg.body:
        parts.append(msg.body)
    text = "".join(parts)
    if attachment_lines:
        if text:
            text += "\n\n"
        text += "\n".join(attachment_lines)
    return text


class SlackSender:
    def __init__(self, cfg: SlackConfig, api_base: str = SLACK_API_BASE):
        self.cfg = cfg
        self.api_base = api_base

    def name(self) -> str:
        return "slack"

    def _can_upload(self) -> bool:
        return bool(self.cfg.token) and bool(self.cfg.channel)

    def send(self, msg: Message) -> None:
        if not self.cfg.dest:
            raise NotifyError("slack: SLACK_DST is required")

        link_lines = []
        uploads = []
        for a in msg.attachments:
            if not is_url(a) and self._can_upload():
                uploads.append(a)
                continue
            link_lines.append(format_attachment_line(a))

        self._post_webhook(_slack_text(msg, link_lines))
        for path in uploads:
            self._upload_file(path)

    def _post_webhook(self, text: str) -> None:
        body = json.dumps({"text": text}).encode("utf-8")
        post(self.cfg.dest, body, {"Content-Type": "application/json"}, tool="slack")

    def _upload_file(self, path: str) -> None:
        att = read_local_attachment(path)

        form = urllib.parse.urlencode({"filename": att.name, "length": str(len(att.data))}).encode()
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Bearer {self.cfg.token}",
        }
        start = json.loads(
            post_and_read(f"{self.api_base}/files.getUploadURLExternal", form, headers, tool="slack")
        )
        if not start.get("ok"):
            raise NotifyError(f"slack: files.getUploadURLExternal: {start.get('error', '')}")

        upload_body, content_type = build_multipart({}, "file", att.name, att.data)
        try:
            post(start["upload_url"], upload_body, {"Content-Type": content_type}, tool="slack")
        except NotifyError as e:
            raise NotifyError(f"slack: upload file: {e}") from e

        complete = {
            "channel_id": self.cfg.channel,
            "files": [{"id": start["file_id"], "title": att.name}],
        }
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {self.cfg.token}",
        }
        result = json.loads(
            post_and_read(
                f"{self.api_base}/files.completeUploadExternal",
                json.dumps(complete).encode("utf-8"),
                headers,
                tool="slack",
            )
        )
        if not result.get("ok"):
            raise NotifyError(f"slack: files.completeUploadExternal: {result.get('error', '')}")
