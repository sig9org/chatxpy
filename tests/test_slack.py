import json

import pytest

from chatxpy import notify
from chatxpy.notify.slack import SlackSender


def test_send_missing_dest_raises():
    sender = SlackSender(notify.SlackConfig())
    with pytest.raises(notify.NotifyError, match="SLACK_DST"):
        sender.send(notify.Message(subject="hi"))


def test_send_posts_webhook_text(fake_server):
    fake_server.set_response(200, b"ok")
    sender = SlackSender(notify.SlackConfig(dest=fake_server.url))

    sender.send(notify.Message(subject="Deploy", body="hi", mentions=[notify.Mention(id="U1")]))

    assert len(fake_server.requests) == 1
    payload = json.loads(fake_server.requests[0]["body"])
    assert "*Deploy*" in payload["text"]
    assert "<@U1>" in payload["text"]
    assert "hi" in payload["text"]


def test_send_without_upload_credentials_links_local_attachment(fake_server, tmp_path):
    fake_server.set_response(200, b"ok")
    f = tmp_path / "report.txt"
    f.write_text("data")
    sender = SlackSender(notify.SlackConfig(dest=fake_server.url))

    sender.send(notify.Message(body="hi", attachments=[str(f)]))

    assert len(fake_server.requests) == 1  # no upload flow without token+channel
    payload = json.loads(fake_server.requests[0]["body"])
    assert f"- report.txt ({f})" in payload["text"]


def test_send_uploads_local_file_via_three_step_flow(fake_server, tmp_path):
    responses = [
        (200, b"ok"),  # webhook post
        (200, {"ok": True, "upload_url": f"{fake_server.url}/upload", "file_id": "F1"}),
        (200, b""),  # raw file bytes to upload_url
        (200, {"ok": True}),  # files.completeUploadExternal
    ]
    state = {"n": 0}

    def responder(handler):
        status, payload = responses[state["n"]]
        state["n"] += 1
        return status, payload

    fake_server.set_responder(responder)

    f = tmp_path / "report.txt"
    f.write_text("data")
    cfg = notify.SlackConfig(dest=fake_server.url, token="xoxb-tok", channel="C1")
    sender = SlackSender(cfg, api_base=fake_server.url)

    sender.send(notify.Message(body="hi", attachments=[str(f)]))

    assert state["n"] == 4
    upload_req = fake_server.requests[2]
    assert upload_req["headers"]["Content-Type"].startswith("multipart/form-data")
    assert b"data" in upload_req["body"]
    complete_req = fake_server.requests[3]
    assert json.loads(complete_req["body"])["files"][0]["id"] == "F1"


def test_send_error_status_raises(fake_server):
    fake_server.set_response(500, b"boom")
    sender = SlackSender(notify.SlackConfig(dest=fake_server.url))

    with pytest.raises(notify.NotifyError, match="500"):
        sender.send(notify.Message(body="x"))
