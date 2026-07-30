import pytest

from chatxpy import notify


def test_parse_mention_id_only():
    m = notify.parse_mention("U123")
    assert m.id == "U123"
    assert m.label == ""
    assert m.display_label() == "U123"


def test_parse_mention_id_and_label():
    m = notify.parse_mention(" U123 : Jane Doe ")
    assert m.id == "U123"
    assert m.label == "Jane Doe"
    assert m.display_label() == "Jane Doe"


def test_parse_mention_empty_raises():
    with pytest.raises(ValueError):
        notify.parse_mention("   ")


def test_parse_mention_missing_id_raises():
    with pytest.raises(ValueError):
        notify.parse_mention(":label-only")


def test_message_validate_requires_subject_or_body():
    with pytest.raises(ValueError):
        notify.Message().validate()
    notify.Message(subject="hi").validate()
    notify.Message(body="hi").validate()


def test_config_from_env():
    env = {
        "WEBEX_TOKEN": "t",
        "WEBEX_DST": "d",
        "MSTEAMS_DST": "m",
        "SLACK_DST": "s",
        "SLACK_TOKEN": "st",
        "SLACK_CHANNEL": "sc",
    }
    cfg = notify.config_from_env(env)
    assert cfg.webex.token == "t" and cfg.webex.dest == "d"
    assert cfg.teams.dest == "m"
    assert cfg.slack.dest == "s"
    assert cfg.slack.token == "st"
    assert cfg.slack.channel == "sc"


def test_config_from_env_defaults_to_empty_when_unset():
    cfg = notify.config_from_env({})
    assert cfg.webex.dest == "" and cfg.teams.dest == "" and cfg.slack.dest == ""


def test_senders_only_enabled_when_dest_set():
    cfg = notify.Config(slack=notify.SlackConfig(dest="https://example.invalid"))
    names = [s.name() for s in notify.senders(cfg)]
    assert names == ["slack"]


def test_senders_order_is_webex_teams_slack():
    cfg = notify.Config(
        slack=notify.SlackConfig(dest="s"),
        webex=notify.WebexConfig(token="t", dest="w"),
        teams=notify.TeamsConfig(dest="m"),
    )
    names = [s.name() for s in notify.senders(cfg)]
    assert names == ["webex", "teams", "slack"]


def test_dispatcher_raises_when_no_recipients():
    dispatcher = notify.Dispatcher(notify.Config())
    with pytest.raises(notify.NoRecipientsError):
        dispatcher.send(notify.Message(subject="hi"))


def test_dispatcher_send_reports_per_tool_results():
    calls = []

    class _FakeSender:
        def __init__(self, ok: bool):
            self._ok = ok

        def name(self):
            return "fake-ok" if self._ok else "fake-fail"

        def send(self, msg):
            calls.append(self.name())
            if not self._ok:
                raise notify.NotifyError("boom")

    dispatcher = notify.Dispatcher(notify.Config())
    dispatcher._senders = [_FakeSender(True), _FakeSender(False)]
    results = dispatcher.send(notify.Message(subject="hi"))

    assert calls == ["fake-ok", "fake-fail"]
    assert results[0].tool == "fake-ok" and results[0].error is None
    assert results[1].tool == "fake-fail" and isinstance(results[1].error, notify.NotifyError)


def test_dispatcher_send_validates_message_first():
    dispatcher = notify.Dispatcher(notify.Config(slack=notify.SlackConfig(dest="s")))
    with pytest.raises(ValueError):
        dispatcher.send(notify.Message())
