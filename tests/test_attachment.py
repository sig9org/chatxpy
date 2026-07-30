import pytest

from chatxpy.notify import attachment as att
from chatxpy.notify.errors import NotifyError


def test_is_url():
    assert att.is_url("https://example.com/a.png")
    assert att.is_url("http://example.com")
    assert not att.is_url("./local/file.png")
    assert not att.is_url("relative/path")
    assert not att.is_url("C:\\local\\file.png")


def test_attachment_name_local():
    assert att.attachment_name("/tmp/dir/report.pdf") == "report.pdf"


def test_attachment_name_url():
    assert att.attachment_name("https://example.com/path/report.pdf") == "report.pdf"


def test_attachment_name_url_without_path_falls_back_to_ref():
    ref = "https://example.com"
    assert att.attachment_name(ref) == ref


def test_format_attachment_line_local():
    assert att.format_attachment_line("./report.pdf") == "- report.pdf (./report.pdf)"


def test_format_attachment_line_url():
    line = att.format_attachment_line("https://example.com/report.pdf")
    assert line == "- [report.pdf](https://example.com/report.pdf)"


def test_read_local_attachment(tmp_path):
    p = tmp_path / "note.txt"
    p.write_text("hello")
    result = att.read_local_attachment(str(p))
    assert result.name == "note.txt"
    assert result.data == b"hello"
    assert result.content_type in ("text/plain", "application/octet-stream")


def test_read_local_attachment_missing_raises(tmp_path):
    with pytest.raises(NotifyError):
        att.read_local_attachment(str(tmp_path / "does-not-exist.bin"))
