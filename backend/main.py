import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, HTTPException, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError

from . import workflow as flow
from .config import NOTICE, ROOT, Settings
from .models import Case, Change, Model, Revision, Start, Turn
from .pack import load_pack
from .providers import Providers
from .storage import Store

log = logging.getLogger("uvicorn.error")


class Speech(Model):
    case: UUID
    revision: int
    rate: int | None = Field(None, ge=8000, le=96000)


def create_app(settings=None):
    s = settings or Settings()
    pack = load_pack(s.approved_pack_sha256)
    store = Store(s.database, pack.digest)
    providers = Providers(s)
    origins = s.origins.split(",")

    @asynccontextmanager
    async def lifespan(app):
        yield
        await providers.close()

    app = FastAPI(title="VoiceBrain Citizen", lifespan=lifespan)
    app.state.providers = providers
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def audit(request, call_next):
        start = time.monotonic()
        if request.method in ("POST", "DELETE") and request.headers.get(
            "origin"
        ) not in [None, *origins]:
            return Response(status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        log.info(
            json.dumps(
                {
                    "method": request.method,
                    "status": response.status_code,
                    "ms": round(1000 * (time.monotonic() - start), 2),
                }
            )
        )
        return response

    @app.get("/api/config")
    def config():
        return {
            "demo": pack.demo,
            "ai": s.ai,
            "stt": s.stt,
            "tts": s.tts,
            "notice": NOTICE,
            "example": pack.meta.example,
            "name": pack.pathway.name,
        }

    @app.post("/api/cases", status_code=201)
    def start(x: Start):
        c = Case(language=x.language)
        store.create(c)
        return flow.view(c, pack)

    @app.get("/api/cases/{id}")
    def read(id: UUID):
        return flow.view(store.get(id), pack)

    @app.delete("/api/cases/{id}", status_code=204)
    def delete(id: UUID):
        store.delete(id)

    def commit(c):
        store.save(c)
        return flow.view(c, pack)

    @app.post("/api/cases/{id}/turn")
    async def turn(id: UUID, x: Turn):
        c = store.get(id, x.revision)
        plan = None
        engine = "rules"
        if s.ai and not flow.guard(x):
            try:
                plan = await providers.interpret(c, pack, x.text)
                engine = "gemini"
            except Exception as exc:
                log.warning(
                    json.dumps({"fallback": "rules", "error": type(exc).__name__})
                )
                engine = "fallback"
        flow.respond(c, pack, x, plan, engine)
        return commit(c)

    @app.post("/api/cases/{id}/change")
    def change(id: UUID, x: Change):
        c = store.get(id, x.revision)
        flow.revise(c, pack, x)
        return commit(c)

    @app.post("/api/cases/{id}/review")
    async def review(id: UUID, x: Revision):
        c = store.get(id, x.revision)
        if flow.stage(c, pack) != "review":
            raise HTTPException(409, "Review all required answers.")
        keys = [r.key for r in flow.active(c, pack)]
        engine = "rules"
        if s.ai:
            try:
                keys = await providers.outline(c, pack, keys)
                engine = "gemini"
            except Exception:
                engine = "fallback"
        flow.finish(c, pack, keys, engine)
        return commit(c)

    @app.get("/api/cases/{id}/export")
    def export(id: UUID):
        return Response(
            flow.export(store.get(id), pack),
            media_type="text/markdown",
            headers={"Content-Disposition": "attachment; filename=voicebrain-case.md"},
        )

    @app.websocket("/api/speech")
    async def speech(ws: WebSocket):
        if ws.headers.get("origin") not in [None, *origins]:
            return await ws.close(code=1008)
        await ws.accept()
        try:
            async with asyncio.timeout(50):
                x = Speech.model_validate(await ws.receive_json())
                c = store.get(x.case, x.revision)
                if x.rate and s.stt == "gemini":
                    data = bytearray()
                    while True:
                        frame = await ws.receive_bytes()
                        if not frame:
                            break
                        data.extend(frame)
                        if len(data) > x.rate * 60:
                            return await ws.close(code=1009)
                    if not data or len(data) % 2:
                        return await ws.close(code=1003)
                    result = await providers.transcribe(bytes(data), x.rate, c.language)
                    await ws.send_json(result.model_dump())
                elif not x.rate and s.tts == "elevenlabs" and c.history:

                    async def play():
                        async for frame in providers.stream(c.history[-1].reply):
                            await ws.send_bytes(frame)

                    async with asyncio.TaskGroup() as group:
                        tasks = [
                            group.create_task(play()),
                            group.create_task(ws.receive()),
                        ]
                        _, pending = await asyncio.wait(
                            tasks, return_when=asyncio.FIRST_COMPLETED
                        )
                        for task in pending:
                            task.cancel()
                    if not tasks[1].cancelled():
                        return
                else:
                    return await ws.close(code=1008)
                await ws.close()
        except WebSocketDisconnect:
            return
        except (ValidationError, HTTPException, ValueError):
            await ws.close(code=1008)
        except Exception as exc:
            log.warning(json.dumps({"speech_error": type(exc).__name__}))
            try:
                await ws.close(code=1011)
            except (RuntimeError, WebSocketDisconnect):
                pass

    dist = ROOT / "frontend/dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app()
