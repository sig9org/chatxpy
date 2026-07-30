import io

from chatxpy import cli


def _run(args, cwd, monkeypatch):
    monkeypatch.chdir(cwd)
    stdout, stderr = io.StringIO(), io.StringIO()
    code = cli.run(args, stdout, stderr)
    return code, stdout.getvalue(), stderr.getvalue()


def test_help_flag_prints_usage_and_exits_zero(tmp_path, monkeypatch):
    code, out, err = _run(["-h"], tmp_path, monkeypatch)
    assert code == 0
    assert "Usage:" in out
    assert err == ""


def test_version_flag_prints_version(tmp_path, monkeypatch):
    code, out, err = _run(["-v"], tmp_path, monkeypatch)
    assert code == 0
    assert out.strip().startswith("chatxpy")


def test_unknown_flag_exits_two_with_usage(tmp_path, monkeypatch):
    code, out, err = _run(["-nope"], tmp_path, monkeypatch)
    assert code == 2
    assert "Usage:" in err


def test_missing_subject_and_body_exits_two(tmp_path, monkeypatch):
    code, out, err = _run([], tmp_path, monkeypatch)
    assert code == 2
    assert "neither subject nor body" in err


def test_invalid_mention_exits_two(tmp_path, monkeypatch):
    code, out, err = _run(["-subject", "hi", "-mention", ":nolabel"], tmp_path, monkeypatch)
    assert code == 2
    assert "invalid mention" in err


def test_no_recipients_when_no_config_exits_one(tmp_path, monkeypatch):
    code, out, err = _run(["-subject", "hi"], tmp_path, monkeypatch)
    assert code == 1
    assert "no chat tool is enabled" in err


def test_send_reports_success_per_tool(tmp_path, monkeypatch, fake_server):
    fake_server.set_response(200, b"ok")
    (tmp_path / "config.ini").write_text(f'[default]\nSLACK_DST="{fake_server.url}"\n')

    code, out, err = _run(["-subject", "hi", "-body", "world"], tmp_path, monkeypatch)

    assert code == 0
    assert "slack: sent" in out
    assert err == ""


def test_send_failure_exits_one_and_reports_tool_error(tmp_path, monkeypatch, fake_server):
    fake_server.set_response(500, b"boom")
    (tmp_path / "config.ini").write_text(f'[default]\nSLACK_DST="{fake_server.url}"\n')

    code, out, err = _run(["-subject", "hi"], tmp_path, monkeypatch)

    assert code == 1
    assert err.startswith("slack:")


def test_send_uses_named_profile(tmp_path, monkeypatch, fake_server):
    fake_server.set_response(200, b"ok")
    (tmp_path / "config.ini").write_text(
        "[default]\nSLACK_DST=\"\"\n\n" f'[work]\nSLACK_DST="{fake_server.url}"\n'
    )

    code, out, err = _run(["-subject", "hi", "-profile", "work"], tmp_path, monkeypatch)

    assert code == 0
    assert "slack: sent" in out


def test_mention_comma_separated_and_repeated():
    parser = cli.build_parser()
    ns = parser.parse_args(["-mention", "a,b", "-m", "c"])
    assert ns.mentions == ["a", "b", "c"]


def test_attach_comma_separated_and_repeated():
    parser = cli.build_parser()
    ns = parser.parse_args(["-attach", "x,y", "-a", "z"])
    assert ns.attachments == ["x", "y", "z"]
