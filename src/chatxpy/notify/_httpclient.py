"""Minimal HTTP helpers shared by the chat tool senders. Uses only the
standard library so the packaged binary has no runtime dependencies.
"""
from __future__ import annotations

import mimetypes
import urllib.error
import urllib.request
import uuid

from .errors import NotifyError

_MAX_ERROR_BODY = 4096


def post(url: str, data: bytes, headers: dict, tool: str) -> None:
    """POSTs data to url and raises NotifyError if the response status is
    >= 300. Does not return the response body.
    """
    post_and_read(url, data, headers, tool)


def post_and_read(url: str, data: bytes, headers: dict, tool: str) -> bytes:
    """POSTs data to url, raises NotifyError if the response status is
    >= 300, and returns the response body otherwise.
    """
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req) as resp:
            status = resp.status
            body = resp.read()
            if status >= 300:
                raise NotifyError(
                    f"{tool}: unexpected status {status}: "
                    f"{body[:_MAX_ERROR_BODY].decode('utf-8', 'replace')}"
                )
            return body
    except urllib.error.HTTPError as e:
        body = e.read(_MAX_ERROR_BODY)
        raise NotifyError(
            f"{tool}: unexpected status {e.code}: {body.decode('utf-8', 'replace')}"
        ) from e
    except urllib.error.URLError as e:
        raise NotifyError(f"{tool}: request failed: {e}") from e


def build_multipart(fields: dict, file_field: str, filename: str, data: bytes) -> tuple[bytes, str]:
    """Builds a multipart/form-data body with the given text fields plus a
    single file field, returning (body, content_type_header_value).
    """
    boundary = uuid.uuid4().hex
    chunks = []
    for key, value in fields.items():
        chunks.append(
            f'--{boundary}\r\n'
            f'Content-Disposition: form-data; name="{key}"\r\n\r\n'
            f'{value}\r\n'.encode("utf-8")
        )
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    chunks.append(
        (
            f'--{boundary}\r\n'
            f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'
            f'Content-Type: {content_type}\r\n\r\n'
        ).encode("utf-8")
        + data
        + b"\r\n"
    )
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"
