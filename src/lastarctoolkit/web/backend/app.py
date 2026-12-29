"""FastAPI application serving the Last Arc Toolkit query API and Svelte SPA."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse

from lastarctoolkit.database import init_db
from lastarctoolkit.shared.settings import settings
from lastarctoolkit.web.backend.apis import (
    auth_router,
    campaigns_router,
    characters_router,
    compendium_router,
    encounters_router,
)
from lastarctoolkit.web.backend.apis.caching import (
    IMMUTABLE_ASSET_CACHE_CONTROL,
    NO_CACHE_CONTROL,
    STATIC_ASSET_CACHE_CONTROL,
)

DEFAULT_FRONTEND_DIST_DIR = Path(
    __file__).resolve().parent.parent / "frontend" / "dist"

_DISABLED_DOC_PATHS = frozenset(
    {"docs", "docs/oauth2-redirect", "redoc", "openapi.json"}
)


def create_app(
    frontend_dist_dir: Path | None = None,
    *,
    debug: bool | None = None,
) -> FastAPI:
    """Create and configure the Last Arc Toolkit FastAPI application."""

    dist_dir = (
        Path(frontend_dist_dir)
        if frontend_dist_dir is not None
        else DEFAULT_FRONTEND_DIST_DIR
    )
    is_debug = settings.is_debug if debug is None else debug

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        init_db()
        yield

    fastapi_app = FastAPI(
        title=settings.app_name or "Last Arc Toolkit API",
        version="1.1.9",
        description="Compendium query API and web server for Last Arc Toolkit.",
        debug=is_debug,
        docs_url="/docs" if is_debug else None,
        redoc_url="/redoc" if is_debug else None,
        openapi_url="/openapi.json" if is_debug else None,
        lifespan=lifespan,
    )

    fastapi_app.add_middleware(GZipMiddleware, minimum_size=1000)
    fastapi_app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://0.0.0.0:5173",
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    fastapi_app.include_router(compendium_router)
    fastapi_app.include_router(auth_router)
    fastapi_app.include_router(campaigns_router)
    fastapi_app.include_router(characters_router)
    fastapi_app.include_router(encounters_router)

    resolved_dist_dir = dist_dir.resolve()

    @fastapi_app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> Any:
        """Serve static files with appropriate cache headers or fallback to index.html."""

        normalized_path = full_path.strip("/")
        if (
            normalized_path in {"v1/api", "api"}
            or normalized_path.startswith(("v1/api/", "api/"))
            or normalized_path in _DISABLED_DOC_PATHS
            or normalized_path.startswith(("docs/", "redoc/"))
        ):
            raise HTTPException(status_code=404, detail="Not Found")

        if dist_dir.is_dir():
            if full_path:
                candidate = (dist_dir / full_path).resolve()
                if candidate.is_file() and candidate.is_relative_to(resolved_dist_dir):
                    rel_path = candidate.relative_to(resolved_dist_dir).as_posix()
                    if rel_path.startswith("_app/immutable/"):
                        cache_control = IMMUTABLE_ASSET_CACHE_CONTROL
                    elif rel_path in {"index.html", "_app/version.json"}:
                        cache_control = NO_CACHE_CONTROL
                    else:
                        cache_control = STATIC_ASSET_CACHE_CONTROL
                    return FileResponse(
                        candidate,
                        headers={"Cache-Control": cache_control},
                    )

            index_file = dist_dir / "index.html"
            if index_file.is_file():
                return FileResponse(
                    index_file,
                    headers={"Cache-Control": NO_CACHE_CONTROL},
                )

        return JSONResponse(
            status_code=200,
            content={
                "status": "ok",
                "message": (
                    "Last Arc Toolkit API is running. "
                    "Build the Svelte frontend in src/lastarctoolkit/web/frontend to serve the UI."
                ),
            },
        )

    return fastapi_app


app = create_app()

__all__ = ["DEFAULT_FRONTEND_DIST_DIR", "app", "create_app"]
