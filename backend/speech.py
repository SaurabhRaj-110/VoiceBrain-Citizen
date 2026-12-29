import asyncio
import logging
from uuid import UUID
from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from pydantic import Field
from starlette.concurrency import run_in_threadpool
from .models import Model
from .security import COOKIE
from .contracts import Recognizer, Speaker


class Speech(Model):
    case: UUID
    revision: int = Field(ge=0)
    rate: int | None = Field(None, ge=8000, le=48000)


def install(app, settings, store, origins, limits, stt: Recognizer, tts: Speaker):
    @app.websocket("/api/speech")
    async def speech(ws: WebSocket):
        if ws.headers.get("origin") not in origins or not limits.allow(
            ("ws", ws.client.host), 20
        ):
            return await ws.close(1008)
        await ws.accept()
        try:
            async with asyncio.timeout(50):
                token = ws.cookies.get(COOKIE, "")
                owner, _ = await run_in_threadpool(store.identity, token)
                raw = await asyncio.wait_for(ws.receive_text(), 5)
                if len(raw) > 512:
                    return await ws.close(1009)
                x = Speech.model_validate_json(raw)

                async def authorize():
                    if (await run_in_threadpool(store.identity, token))[0] != owner:
                        raise ValueError()
                    c = await run_in_threadpool(store.get, owner, x.case, x.revision)
                    if not c.consent:
                        raise ValueError()
                    return c

                c = await authorize()
                if x.rate and settings.stt == "gemini":
                    data = bytearray()
                    while True:
                        part = await ws.receive_bytes()
                        if not part:
                            break
                        if len(part) > 65536 or len(data) + len(part) > x.rate * 60:
                            return await ws.close(1009)
                        data.extend(part)
                    if not data or len(data) % 2:
                        return await ws.close(1003)
                    await authorize()
                    result = await stt.transcribe(bytes(data), x.rate, c.language)
                    await authorize()
                    await ws.send_json(result.model_dump())
                elif not x.rate and settings.tts == "elevenlabs" and c.history:

                    async def play():
                        async for part in tts.stream(c.history[-1].reply, c.language):
                            await ws.send_bytes(part)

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
                    return await ws.close(1008)
                await ws.close()
        except WebSocketDisconnect:
            return
        except (HTTPException, ValueError, KeyError):
            await ws.close(1008)
        except Exception as exc:
            logging.getLogger("uvicorn.error").warning(
                '{"speech_error":"%s"}', type(exc).__name__
            )
            try:
                await ws.close(1011)
            except (RuntimeError, WebSocketDisconnect):
                pass
