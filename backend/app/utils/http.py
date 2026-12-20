"""Small HTTP/response helpers shared by routers."""

from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import Response

_SAFE_FILENAME = re.compile(r"[^A-Za-z0-9_-]+")
_DOWNLOAD_TZ = ZoneInfo("Asia/Karachi")


def download_filename_stamp(when: datetime | None = None) -> str:
    """12-hour stamp for download names, e.g. 2026-08-10_02-48-15_PM."""
    local = (when or datetime.now(_DOWNLOAD_TZ)).astimezone(_DOWNLOAD_TZ)
    return local.strftime("%Y-%m-%d_%I-%M-%S_%p")


def safe_download_filename(stem: str, *, fallback: str, extension: str) -> str:
    """
    Build a Content-Disposition-safe attachment filename.

    Strips quotes/CRLF/path characters; keeps only [A-Za-z0-9_-].
    Extension should include the leading dot (e.g. ".xlsx").
    """
    cleaned = _SAFE_FILENAME.sub("_", stem).strip("_").lower()
    if not cleaned:
        cleaned = fallback
    if not extension.startswith("."):
        extension = f".{extension}"
    return f"{cleaned}{extension}"


def xlsx_attachment_response(*, content: bytes, filename: str) -> Response:
    """Standard browser download response for generated Excel workbooks."""
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
