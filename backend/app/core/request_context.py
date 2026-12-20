"""Per-request client identity for audit trails (LAN IP + optional device label)."""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass

from starlette.requests import Request

CLIENT_NAME_HEADER = "x-fwms-client-name"


def is_generic_client_label(label: str | None) -> bool:
    """True for placeholders / legacy LAN-{API-host} auto names — omit from Audit."""
    if not label:
        return True
    cleaned = " ".join(label.strip().split())
    if not cleaned:
        return True
    if cleaned.casefold() == "this device":
        return True
    # Legacy frontend default when the UI was opened via the API host LAN IP.
    if cleaned.upper().startswith("LAN-"):
        rest = cleaned[4:]
        octets = rest.split(".")
        if len(octets) == 4 and all(part.isdigit() for part in octets):
            return True
    return False


@dataclass(frozen=True, slots=True)
class ClientIdentity:
    ip: str | None = None
    label: str | None = None

    def display_actor(self) -> str:
        """Human-facing actor string for audit rows (IP, plus user-set device name only)."""
        parts: list[str] = []
        if self.ip:
            parts.append(self.ip)
        # Prefer explicit device label only — never invent LAN-{server-ip}.
        label = self.label
        if label and not is_generic_client_label(label) and label not in parts:
            parts.append(label)
        if parts:
            return " · ".join(parts)[:120]
        return "system"


_client_identity: ContextVar[ClientIdentity] = ContextVar(
    "fwms_client_identity",
    default=ClientIdentity(),
)


def get_client_identity() -> ClientIdentity:
    return _client_identity.get()


def set_client_identity(identity: ClientIdentity) -> None:
    _client_identity.set(identity)


def reset_client_identity() -> None:
    _client_identity.set(ClientIdentity())


def extract_client_ip(request: Request) -> str | None:
    """Prefer first X-Forwarded-For hop, else the direct peer address."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first[:64]
    if request.client and request.client.host:
        return request.client.host[:64]
    return None


def extract_client_label(request: Request) -> str | None:
    raw = request.headers.get(CLIENT_NAME_HEADER)
    if not raw:
        return None
    cleaned = " ".join(raw.strip().split())
    if not cleaned or is_generic_client_label(cleaned):
        return None
    return cleaned[:120]


def identity_from_request(request: Request) -> ClientIdentity:
    """IP + optional device header only. No reverse DNS on the request path."""
    return ClientIdentity(
        ip=extract_client_ip(request),
        label=extract_client_label(request),
    )
