import json

import pytest

from chatxpy import notify
from chatxpy.notify.teams import TeamsSender


def test_send_missing_dest_raises():
    sender = TeamsSender(notify.TeamsConfig())
    with pytest.raises(notify.NotifyError, match="MSTEAMS_DST"):
        sender.send(notify.Message(subject="hi"))


def test_send_posts_adaptive_card(fake_server):
    fake_server.set_response(200, b"1")
    sender = TeamsSender(notify.TeamsConfig(dest=fake_server.url))

    sender.send(
        notify.Message(
            subject="Deploy",
            body="**done**",
            mentions=[notify.Mention(id="user-guid", label="Jane")],
            attachments=["https://example.com/report.pdf"],
        )
    )

    assert len(fake_server.requests) == 1
    payload = json.loads(fake_server.requests[0]["body"])
    card = payload["attachments"][0]["content"]
    assert card["type"] == "AdaptiveCard"

    blocks = card["body"]
    assert blocks[0]["text"] == "Deploy"
    assert "<at>Jane</at>" in blocks[1]["text"]
    assert "**done**" in blocks[1]["text"]
    assert "report.pdf" in blocks[1]["text"]
    assert card["msteams"]["entities"][0]["mentioned"]["id"] == "user-guid"


def test_send_error_status_raises(fake_server):
    fake_server.set_response(404, b"nope")
    sender = TeamsSender(notify.TeamsConfig(dest=fake_server.url))

    with pytest.raises(notify.NotifyError, match="404"):
        sender.send(notify.Message(body="x"))
