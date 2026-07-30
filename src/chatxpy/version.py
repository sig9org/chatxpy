"""Build-time version information for chatxpy."""

# NAME is the tool's display name.
NAME = "chatxpy"

# VERSION is baked in at build time by `task build` (see scripts/write_version.py
# and Taskfile.yml), which writes ._version.py from the latest git tag before
# invoking PyInstaller. It falls back to "dev" outside of a packaged build.
try:
    from ._version import VERSION
except ImportError:
    VERSION = "dev"


def version_string() -> str:
    """Returns the "name version" string shown by -v/-version and -h/-help."""
    return f"{NAME} {VERSION}"
