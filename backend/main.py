import asyncio
import logging
import sqlite3
import time
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import documents, speech
from .api import routes
from .config import NOTICE, ROOT, Settings
from .pack import load_pack
from .providers import Providers
from .security import Boundary, Limits, failure, sessions
from .storage import Store


def create_app(settings=None, *, providers=None):
    s = settings or Settings()
    pack = load_pack(s.approved_pack_sha256, s.service, s.ocr_languages)
    store = Store(s.database, pack.digest, s.retention_days, s.require_account)
    providers = providers or Providers(s)
    origins = [o.strip() for o in s.origins.split(",")]
    if not all(o.startswith(("http://", "https://")) and "*" not in o for o in origins):
        raise ValueError("Explicit HTTP origins required")
    if s.hosted and (
        not s.secure_cookie
        or not s.require_account
        or any(not origin.startswith("https://") for origin in origins)
    ):
        raise ValueError(
            "Hosted mode requires HTTPS origins, secure cookies and accounts"
        )
    limits = Limits()

    async def cleanup():
        while True:
            await asyncio.sleep(600)
            await asyncio.to_thread(store.purge)

    @asynccontextmanager
    async def lifespan(app):
        await asyncio.to_thread(store.purge)
        job = asyncio.create_task(cleanup())
        try:
            yield
        finally:
            job.cancel()
            with suppress(asyncio.CancelledError):
                await job
            await providers.close()

    app = FastAPI(title="VoiceBrain Citizen", version="3.0", lifespan=lifespan)
    app.state.providers = providers
    app.state.store = store
    app.add_middleware(
        Boundary,
        origins=origins,
        limits=limits,
        rate=s.requests_per_minute,
        hosted=s.hosted,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_credentials=True,
        allow_origins=origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation(req, exc):
        return failure(422, "Invalid request fields.")

    @app.exception_handler(HTTPException)
    async def http_error(req, exc):
        return failure(exc.status_code, exc.detail)

    @app.exception_handler(sqlite3.Error)
    async def unavailable(req, exc):
        return failure(503, "Storage temporarily unavailable.")

    @app.middleware("http")
    async def audit(request, call_next):
        start = time.monotonic()
        try:
            response = await call_next(request)
        except Exception:
            response = failure(500, "Unable to complete request.")
        if s.hosted:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "X-Frame-Options": "DENY",
                "Permissions-Policy": "camera=(), geolocation=(), microphone=(self)",
            }
        )
        logging.getLogger("uvicorn.error").info(
            '{"method":"%s","status":%d,"ms":%.2f}',
            request.method if request.method in ("POST", "GET", "DELETE") else "other",
            response.status_code,
            1000 * (time.monotonic() - start),
        )
        return response

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/ready")
    def ready():
        store.recent("probe")
        return {"status": "ready", "service": pack.meta.id, "kind": pack.meta.kind}

    @app.get("/api/config")
    def config():
        return dict(
            demo=pack.demo,
            ai=s.ai,
            stt=s.stt,
            tts=s.tts,
            notice=NOTICE,
            example=pack.meta.example,
            name=pack.pathway.name,
            kind=pack.meta.kind,
            require_account=s.require_account,
            retention_days=s.retention_days,
        )

    auth, identity = sessions(store, s)
    app.include_router(auth)
    app.include_router(routes(store, identity, s, pack, providers, limits))
    documents.install(app, identity, pack, s, limits)
    speech.install(app, s, store, origins, limits, providers, providers)
    dist = ROOT / "frontend/dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app()
