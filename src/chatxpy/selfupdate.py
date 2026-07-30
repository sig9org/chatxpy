"""Lets chatxpy update its own PyInstaller-built binary from GitHub
releases. Only meaningful when running as a packaged binary (built via
`task build`, see Taskfile.yml) rather than via `python -m chatxpy`.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import stat
import sys
import tempfile
import urllib.error
import urllib.request

from . import debugx

# REPOSITORY is "owner/repo" on GitHub, where release binaries are
# published (see Taskfile.yml `build` for the naming convention).
REPOSITORY = "sig9org/chatxpy"


class SelfUpdateError(Exception):
    pass


def _parse_version(v: str) -> tuple[int, ...]:
    v = v.strip().lstrip("vV")
    nums = []
    for part in re.split(r"[.\-+]", v):
        if not part.isdigit():
            break
        nums.append(int(part))
    return tuple(nums) if nums else (0,)


def _is_newer(latest: str, current: str) -> bool:
    return _parse_version(latest) > _parse_version(current)


def _platform_asset_suffix() -> tuple[str, str, str]:
    goos = {"Darwin": "darwin", "Linux": "linux", "Windows": "windows"}.get(
        platform.system(), platform.system().lower()
    )
    arch_map = {
        "x86_64": "amd64",
        "amd64": "amd64",
        "aarch64": "arm64",
        "arm64": "arm64",
        "i386": "386",
        "i686": "386",
    }
    goarch = arch_map.get(platform.machine().lower(), platform.machine().lower())
    ext = ".exe" if goos == "windows" else ""
    return goos, goarch, ext


def _fetch_latest_release(repository: str) -> dict:
    url = f"https://api.github.com/repos/{repository}/releases/latest"
    req = urllib.request.Request(
        url, headers={"Accept": "application/vnd.github+json", "User-Agent": "chatxpy-selfupdate"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())
    except urllib.error.URLError as e:
        raise SelfUpdateError(f"selfupdate: detect latest release: {e}") from e


def _find_asset(release: dict, binary_name: str, goos: str, goarch: str, ext: str) -> dict | None:
    wanted_suffix = f"{goos}_{goarch}{ext}"
    for asset in release.get("assets", []):
        name = asset.get("name", "")
        if name.startswith(binary_name) and name.endswith(wanted_suffix):
            return asset
    return None


def update(current_version: str, repository: str = REPOSITORY) -> str:
    """Checks GitHub for a release newer than current_version and, if
    found, replaces the running binary in place. Returns a human-readable
    outcome message.
    """
    debugx.printf("checking %s for a release newer than %s", repository, current_version)

    release = _fetch_latest_release(repository)
    latest_version = str(release.get("tag_name", "")).strip()
    goos, goarch, ext = _platform_asset_suffix()
    if not latest_version:
        raise SelfUpdateError(f"selfupdate: no release found for {goos}/{goarch}")

    asset = _find_asset(release, "chatxpy", goos, goarch, ext)
    if asset is None:
        raise SelfUpdateError(f"selfupdate: no release asset found for {goos}/{goarch}")
    debugx.printf("latest release found: %s (%s)", latest_version, asset["name"])

    if current_version and current_version != "dev" and not _is_newer(latest_version, current_version):
        return f"already up to date (current {current_version}, latest {latest_version})"

    exe = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(sys.argv[0])
    debugx.printf("updating executable at %s", exe)

    _replace_executable(exe, asset["browser_download_url"])
    return f"updated to version {latest_version}"


def _replace_executable(exe: str, download_url: str) -> None:
    tmp_fd, tmp_path = tempfile.mkstemp(prefix="chatxpy-update-")
    os.close(tmp_fd)
    try:
        urllib.request.urlretrieve(download_url, tmp_path)  # noqa: S310 - trusted release URL
        st = os.stat(exe)
        os.chmod(tmp_path, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
        if platform.system() == "Windows":
            old_path = exe + ".old"
            if os.path.exists(old_path):
                os.remove(old_path)
            os.replace(exe, old_path)
            shutil.move(tmp_path, exe)
        else:
            os.replace(tmp_path, exe)
    except OSError as e:
        raise SelfUpdateError(f"selfupdate: update failed: {e}") from e
