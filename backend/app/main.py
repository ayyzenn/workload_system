"""FWMS FastAPI application entrypoint."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.v1.router import api_router
from app.core.config import assert_production_database_credentials, get_settings
from app.core.error_handlers import register_exception_handlers
from app.core.live_sync import (
    keys_for_api_path,
    live_sync_hub,
    should_broadcast_mutation,
)
from app.core.ttl_cache import invalidate_preference_derived_caches
from app.core.request_context import (
    identity_from_request,
    reset_client_identity,
    set_client_identity,
)
from app.core.security import (
    assert_production_admin_token,
    assert_production_login_password,
)

_CORS_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
_CORS_HEADERS = [
    "Accept",
    "Content-Type",
    "Authorization",
    "X-FWMS-Client-Name",
]

# Private LAN + loopback origins for local network sharing in development.
# Kept as a regex (not *) so credentialed CORS still works.
_DEV_LAN_ORIGIN_RE = (
    r"https?://("
    r"localhost|127\.0\.0\.1|"
    r"192\.168(?:\.\d{1,3}){2}|"
    r"10(?:\.\d{1,3}){3}|"
    r"172\.(?:1[6-9]|2\d|3[0-1])(?:\.\d{1,3}){2}"
    r")(?::\d+)?"
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    cfg = get_settings()
    assert_production_database_credentials(cfg)
    assert_production_admin_token(cfg)
    assert_production_login_password(cfg)
    from app.db.session import SessionLocal
    from app.db.schema_patches import ensure_schema_patches

    db = SessionLocal()
    try:
        ensure_schema_patches(db)
    finally:
        db.close()
    yield


class ClientIdentityMiddleware:
    """Capture LAN client IP + optional device label for audit recording.

    Pure ASGI so Server-Sent Events are not buffered by BaseHTTPMiddleware.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope, receive=receive)
        set_client_identity(identity_from_request(request))
        try:
            await self.app(scope, receive, send)
        finally:
            reset_client_identity()


class LiveSyncMiddleware:
    """Broadcast invalidate events after successful mutations (LAN SSE clients).

    Pure ASGI — does not wrap/buffer streaming responses.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = scope.get("path", "")
        watch = should_broadcast_mutation(str(method), str(path))
        if not watch:
            await self.app(scope, receive, send)
            return

        published = False

        async def send_wrapper(message: Message) -> None:
            nonlocal published
            if (
                not published
                and message["type"] == "http.response.start"
                and 200 <= int(message["status"]) < 300
            ):
                path_str = str(path)
                path_l = path_str.lower()
                if (
                    "/preferences" in path_l
                    or "/workload" in path_l
                    or "/system/reset" in path_l
                    or "/system/import" in path_l
                ):
                    invalidate_preference_derived_caches()
                live_sync_hub.publish(keys_for_api_path(path_str))
                published = True
            await send(message)

        await self.app(scope, receive, send_wrapper)


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title=cfg.app_name,
        lifespan=lifespan,
        docs_url="/docs" if cfg.is_development else None,
        redoc_url="/redoc" if cfg.is_development else None,
    )

    cors_kwargs: dict[str, object] = {
        "allow_origins": cfg.cors_origins,
        "allow_credentials": True,
        "allow_methods": _CORS_METHODS,
        "allow_headers": _CORS_HEADERS,
    }
    # This app is primarily used on localhost/LAN (including dockerized runs),
    # so keep private-network origin matching enabled in all environments.
    cors_kwargs["allow_origin_regex"] = _DEV_LAN_ORIGIN_RE

    app.add_middleware(CORSMiddleware, **cors_kwargs)
    # Last added runs first: Identity → LiveSync → CORS → routes
    app.add_middleware(LiveSyncMiddleware)
    app.add_middleware(ClientIdentityMiddleware)

    register_exception_handlers(app)

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok", "app": cfg.app_name, "env": cfg.app_env}

    app.include_router(api_router, prefix=cfg.api_prefix)
    return app


app = create_app()


def run() -> None:
    """Start the API with the project defaults (no long uvicorn command needed)."""
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )


if __name__ == "__main__":
    run()
