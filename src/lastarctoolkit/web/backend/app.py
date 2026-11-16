"""FastAPI application serving the Last Arc Toolkit query API and Svelte SPA."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from lastarctoolkit.database import init_db
from lastarctoolkit.web.backend.apis import compendium_router

DEFAULT_FRONTEND_DIST_DIR = (
    Path(__file__).resolve().parent.parent / "frontend" / "dist"
)


def create_app(frontend_dist_dir: Path | None = None) -> FastAPI:
    """Create and configure the Last Arc Toolkit FastAPI application."""

    dist_dir = (
        Path(frontend_dist_dir)
        if frontend_dist_dir is not None
        else DEFAULT_FRONTEND_DIST_DIR
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        init_db()
        yield

    fastapi_app = FastAPI(
        title="Last Arc Toolkit API",
        version="0.1.0",
        description="Compendium query API and web server for Last Arc Toolkit.",
        lifespan=lifespan,
    )

    fastapi_app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
    )

    fastapi_app.include_router(compendium_router)

    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        fastapi_app.mount(
            "/assets",
            StaticFiles(directory=str(assets_dir)),
            name="assets",
        )

    @fastapi_app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> Any:
        """Serve static files or fallback to the Svelte SPA index.html."""

        if full_path in {"v1/api", "api"} or full_path.startswith(
            ("v1/api/", "api/")
        ):
            raise HTTPException(status_code=404, detail="Not Found")

        if dist_dir.is_dir():
            if full_path:
                candidate = (dist_dir / full_path).resolve()
                if (
                    candidate.is_file()
                    and candidate.is_relative_to(dist_dir.resolve())
                ):
                    return FileResponse(candidate)

            index_file = dist_dir / "index.html"
            if index_file.is_file():
                return FileResponse(index_file)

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
