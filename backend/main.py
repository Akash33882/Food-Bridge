import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.staticfiles import StaticFiles

from . import accounts, donations, insights
from .db import ROOT, Session, init_db, now

log = logging.getLogger(__name__)


def sweep():
    with Session() as db:
        insights.maintain(db, now())


async def expire_listings():
    while True:
        try:
            await asyncio.to_thread(sweep)
        except Exception:
            log.exception("Donation expiration sweep failed")
        await asyncio.sleep(30)


def create_app(background=True):
    @asynccontextmanager
    async def lifespan(_):
        worker = None
        if background:
            init_db()
            worker = asyncio.create_task(expire_listings())
        try:
            yield
        finally:
            if worker:
                worker.cancel()
                with suppress(asyncio.CancelledError):
                    await worker

    app = FastAPI(title="Food Bridge", version="1.0.0", lifespan=lifespan)
    origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in origins.split(",") if x.strip()],
                       allow_methods=["GET", "POST", "PATCH", "PUT"], allow_headers=["Authorization", "Content-Type"])
    app.include_router(accounts.router, prefix="/api")
    app.include_router(donations.router, prefix="/api")
    app.include_router(insights.router, prefix="/api")

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    frontend = ROOT / "frontend" / "dist"
    if frontend.is_dir():
        app.mount("/assets", StaticFiles(directory=frontend / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def serve_frontend(path: str):
            if path == "api" or path.startswith("api/"):
                raise HTTPException(404, "Route not found.")
            return FileResponse(frontend / "index.html")

    return app


app = create_app()
