import io

from chatxpy import debugx


def test_printf_disabled_by_default(monkeypatch):
    buf = io.StringIO()
    monkeypatch.setattr(debugx, "writer", buf)
    debugx.enable(False)
    debugx.printf("hello %s", "world")
    assert buf.getvalue() == ""


def test_printf_enabled_writes_prefixed_line(monkeypatch):
    buf = io.StringIO()
    monkeypatch.setattr(debugx, "writer", buf)
    debugx.enable(True)
    try:
        debugx.printf("hello %s", "world")
    finally:
        debugx.enable(False)
    assert buf.getvalue() == "[debug] hello world\n"


def test_enabled_reflects_last_call():
    debugx.enable(True)
    assert debugx.enabled() is True
    debugx.enable(False)
    assert debugx.enabled() is False
