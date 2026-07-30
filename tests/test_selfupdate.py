import pytest

from chatxpy import selfupdate


def _asset_name_for_current_platform(version: str) -> str:
    goos, goarch, ext = selfupdate._platform_asset_suffix()
    return f"chatxpy_{version}_{goos}_{goarch}{ext}"


def test_update_reports_already_up_to_date(monkeypatch):
    release = {
        "tag_name": "v1.0.0",
        "assets": [
            {
                "name": _asset_name_for_current_platform("v1.0.0"),
                "browser_download_url": "https://example.invalid/asset",
            }
        ],
    }
    monkeypatch.setattr(selfupdate, "_fetch_latest_release", lambda repo: release)

    msg = selfupdate.update("v1.0.0")

    assert "already up to date" in msg


def test_update_raises_when_no_matching_asset(monkeypatch):
    monkeypatch.setattr(
        selfupdate, "_fetch_latest_release", lambda repo: {"tag_name": "v2.0.0", "assets": []}
    )

    with pytest.raises(selfupdate.SelfUpdateError, match="no release asset found"):
        selfupdate.update("v1.0.0")


def test_update_raises_when_no_tag(monkeypatch):
    monkeypatch.setattr(selfupdate, "_fetch_latest_release", lambda repo: {"assets": []})

    with pytest.raises(selfupdate.SelfUpdateError, match="no release found"):
        selfupdate.update("v1.0.0")


def test_update_replaces_executable_when_newer(monkeypatch):
    release = {
        "tag_name": "v2.0.0",
        "assets": [
            {
                "name": _asset_name_for_current_platform("v2.0.0"),
                "browser_download_url": "https://example.invalid/asset",
            }
        ],
    }
    monkeypatch.setattr(selfupdate, "_fetch_latest_release", lambda repo: release)
    calls = []
    monkeypatch.setattr(
        selfupdate, "_replace_executable", lambda exe, url: calls.append((exe, url))
    )

    msg = selfupdate.update("v1.0.0")

    assert msg == "updated to version v2.0.0"
    assert calls and calls[0][1] == "https://example.invalid/asset"


@pytest.mark.parametrize(
    ("latest", "current", "expected"),
    [
        ("v1.2.0", "v1.1.0", True),
        ("v1.1.0", "v1.1.0", False),
        ("v1.0.0", "v1.1.0", False),
        ("v2.0.0", "v1.9.9", True),
    ],
)
def test_is_newer(latest, current, expected):
    assert selfupdate._is_newer(latest, current) is expected
