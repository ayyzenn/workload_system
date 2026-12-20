"""PERF-01: request identity uses IP + label only (no reverse DNS)."""

from __future__ import annotations

from starlette.requests import Request

from app.core.request_context import (
    ClientIdentity,
    extract_client_ip,
    extract_client_label,
    identity_from_request,
    is_generic_client_label,
)


def _request(
    *,
    ip: str = "10.0.0.5",
    forwarded: str | None = None,
    label: str | None = None,
) -> Request:
    headers: list[tuple[bytes, bytes]] = []
    if forwarded is not None:
        headers.append((b"x-forwarded-for", forwarded.encode()))
    if label is not None:
        headers.append((b"x-fwms-client-name", label.encode()))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": headers,
        "client": (ip, 4321),
        "server": ("test", 80),
    }
    return Request(scope)


def test_identity_has_no_hostname_field() -> None:
    assert "hostname" not in ClientIdentity.__dataclass_fields__


def test_identity_from_request_uses_peer_ip() -> None:
    identity = identity_from_request(_request(ip="192.168.1.20"))
    assert identity.ip == "192.168.1.20"
    assert identity.label is None
    assert identity.display_actor() == "192.168.1.20"


def test_identity_prefers_forwarded_for() -> None:
    identity = identity_from_request(
        _request(ip="127.0.0.1", forwarded="10.1.2.3, 10.0.0.1")
    )
    assert identity.ip == "10.1.2.3"


def test_identity_keeps_user_device_label() -> None:
    identity = identity_from_request(_request(label="Lab PC"))
    assert identity.label == "Lab PC"
    assert identity.display_actor() == "10.0.0.5 · Lab PC"


def test_generic_labels_are_dropped() -> None:
    assert is_generic_client_label("this device") is True
    assert is_generic_client_label("LAN-192.168.1.10") is True
    identity = identity_from_request(_request(label="LAN-10.0.0.1"))
    assert identity.label is None
    assert extract_client_label(_request(label="this device")) is None


def test_extract_client_ip_without_peer() -> None:
    request = _request()
    request.scope["client"] = None
    assert extract_client_ip(request) is None
