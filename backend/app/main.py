"""Atlas FastAPI application: middleware, routers and the static frontend."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import ai
from .config import (
    APP_VERSION,
    FRONTEND_DIST,
)
from .db import (
    get_db,
)
from .routes import core, costing, examiner, gambling, holdmyhand, lessons, library, mocks, practice, review, schedule, tutor, writing
from .security import RequestGuard
from .seed import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with get_db() as conn:
        ai.reload_runtime(conn)
    yield


app = FastAPI(title="Atlas — Units 3 & 4 Learning Hub", version=APP_VERSION, lifespan=lifespan)
# No CORS middleware: the UI is served from this origin (and proxied by Vite in development),
# so other sites never need to read Atlas responses.
app.add_middleware(RequestGuard)


for _module in (core, lessons, practice, library, tutor, review, gambling, writing, costing, mocks, examiner, schedule, holdmyhand):
    app.include_router(_module.router)


# ---------------------------------------------------------------------------
# Static frontend (production build)
# ---------------------------------------------------------------------------

if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
    assets = FRONTEND_DIST / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404, "Not found")
        if full_path:
            candidate = (FRONTEND_DIST / full_path).resolve()
            if str(candidate).startswith(str(FRONTEND_DIST.resolve())) and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
