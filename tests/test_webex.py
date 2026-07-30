import json

import pytest

from chatxpy import notify
from chatxpy.notify.webex import WebexSender


def test_send_missing_credentials_raises():
    sender = WebexSender(notify.WebexConfig())
    with pytest.raises(notify.NotifyError, match="WEBEX_TOKEN"):
        sender.send(notify.Message(subject="hi"))


def test_send_posts_markdown_and_bearer_token(fake_server):
    fake_server.set_response(200, {"id": "msg1"})
    cfg = notify.WebexConfig(token="tok123", dest="room1")
    sender = WebexSender(cfg, api_base=fake_server.url)

    sender.send(
        notify.Message(
            subject="Deploy",
            body="**done**",
            mentions=[notify.Mention(id="a@b.com", label="A")],
        )
    )

    assert len(fake_server.requests) == 1
    req = fake_server.requests[0]
    assert req["headers"]["Authorization"] == "Bearer tok123"
    payload = json.loads(req["body"])
    assert payload["roomId"] == "room1"
    assert "**Deploy**" in payload["markdown"]
    assert "<@personEmail:a@b.com|A>" in payload["markdown"]
    assert "**done**" in payload["markdown"]


def test_send_local_attachment_uses_multipart(fake_server, tmp_path):
    fake_server.set_response(200, {"id": "msg1"})
    f = tmp_path / "report.txt"
    f.write_text("data")
    cfg = notify.WebexConfig(token="tok", dest="room1")
    sender = WebexSender(cfg, api_base=fake_server.url)

    sender.send(notify.Message(body="body", attachments=[str(f)]))

    assert len(fake_server.requests) == 2  # one JSON post, one file upload
    file_req = fake_server.requests[1]
    assert file_req["headers"]["Content-Type"].startswith("multipart/form-data")
    assert b"report.txt" in file_req["body"]
    assert b"data" in file_req["body"]


def test_send_error_status_raises(fake_server):
    fake_server.set_response(500, b"boom")
    cfg = notify.WebexConfig(token="tok", dest="room1")
    sender = WebexSender(cfg, api_base=fake_server.url)

    with pytest.raises(notify.NotifyError, match="500"):
        sender.send(notify.Message(body="x"))
