"""Local file and URL attachment helpers shared by the chat tool senders."""
from __future__ import annotations

import dataclasses
import mimetypes
import os
from urllib.parse import urlparse

from .errors import NotifyError


def is_url(ref: str) -> bool:
    """Reports whether ref points to a remote resource rather than a local
    file path.
    """
    try:
        parsed = urlparse(ref)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https")


@dataclasses.dataclass
class LocalAttachment:
    """Holds the bytes and metadata of a file attachment read from disk,
    ready to be uploaded to a chat tool.
    """

    name: str
    content_type: str
    data: bytes


def read_local_attachment(path: str) -> LocalAttachment:
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        raise NotifyError(f"notify: read attachment {path!r}: {e}") from e
    name = os.path.basename(path)
    content_type, _ = mimetypes.guess_type(name)
    if not content_type:
        content_type = "application/octet-stream"
    return LocalAttachment(name=name, content_type=content_type, data=data)


def attachment_name(ref: str) -> str:
    """Returns the display name for an attachment reference, whether it is
    a local path or a URL.
    """
    if is_url(ref):
        parsed = urlparse(ref)
        base = os.path.basename(parsed.path)
        if base not in (".", "/", ""):
            return base
        return ref
    return os.path.basename(ref)


def format_attachment_line(ref: str) -> str:
    """Renders a single attachment reference as a Markdown bullet, used by
    tools that cannot upload the file directly.
    """
    name = attachment_name(ref)
    if is_url(ref):
        return f"- [{name}]({ref})"
    return f"- {name} ({ref.strip()})"
