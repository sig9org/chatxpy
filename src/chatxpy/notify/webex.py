"""Sends messages to Cisco Webex via the Webex REST API."""
from __future__ import annotations

from . import Mention, Message, WebexConfig
from ._httpclient import build_multipart, post
from .attachment import is_url, read_local_attachment
from .errors import NotifyError

WEBEX_API_BASE = "https://webexapis.com/v1/messages"


class WebexSender:
    def __init__(self, cfg: WebexConfig, api_base: str = WEBEX_API_BASE):
        self.cfg = cfg
        self.api_base = api_base

    def name(self) -> str:
        return "webex"

    @staticmethod
    def _mention(m: Mention) -> str:
        kind = "personEmail" if "@" in m.id else "personId"
        return f"<@{kind}:{m.id}|{m.display_label()}>"

    def _markdown(self, msg: Message) -> str:
        parts = []
        if msg.subject:
            parts.append(f"**{msg.subject}**\n\n")
        if msg.mentions:
            parts.append(" ".join(self._mention(m) for m in msg.mentions))
            if msg.body:
                parts.append("\n\n")
        if msg.body:
            parts.append(msg.body)
        return "".join(parts)

    def send(self, msg: Message) -> None:
        if not self.cfg.token or not self.cfg.dest:
            raise NotifyError("webex: WEBEX_TOKEN and WEBEX_DST are required")

        url_attachments = [a for a in msg.attachments if is_url(a)]
        local_attachments = [a for a in msg.attachments if not is_url(a)]

        text = self._markdown(msg)
        if text or url_attachments:
            self._post_json(text, url_attachments)
        for path in local_attachments:
            self._post_file(path)

    def _post_json(self, markdown: str, file_urls: list[str]) -> None:
        import json

        payload: dict = {"roomId": self.cfg.dest}
        if markdown:
            payload["markdown"] = markdown
        if file_urls:
            payload["files"] = file_urls
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.cfg.token}",
        }
        post(self.api_base, json.dumps(payload).encode("utf-8"), headers, tool="webex")

    def _post_file(self, path: str) -> None:
        att = read_local_attachment(path)
        body, content_type = build_multipart({"roomId": self.cfg.dest}, "files", att.name, att.data)
        headers = {"Content-Type": content_type, "Authorization": f"Bearer {self.cfg.token}"}
        post(self.api_base, body, headers, tool="webex")
