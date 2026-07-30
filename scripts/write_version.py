"""Writes VERSION into src/chatxpy/_version.py so PyInstaller-built binaries
report a real version (mirrors Go's `-ldflags -X .../version.Version=...`).
Invoked by `task build` (see Taskfile.yml); not meant to be run manually.
"""
import sys
from pathlib import Path


def main() -> None:
    version, path = sys.argv[1], sys.argv[2]
    Path(path).write_text(f'VERSION = "{version}"\n')


if __name__ == "__main__":
    main()
