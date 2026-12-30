import asyncio
import logging
import time
from uuid import UUID

from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from . import metrics
from .contracts import Recognizer, Speaker
from .models import Model
from .security import COOKIE


class InvalidAudio(Exception):
    pass


class Speech(Model):
    case: UUID
    revision: int = Field(ge=0)
    rate: int | None = Field(None, ge=8000, le=48000)


async def connected(ws, operation, input_complete=None):
    """Cancel pending cloud work when the client abandons a completed upload."""

    async def watch():
        if input_complete is not None:
            await input_complete.wait()
        message = await ws.receive()
        if message["type"] == "websocket.disconnect":
            raise WebSocketDisconnect()
        raise InvalidAudio(1008)

    worker = asyncio.create_task(operation)
    monitor = asyncio.create_task(watch())
    try:
        done, _ = await asyncio.wait(
            (worker, monitor), return_when=asyncio.FIRST_COMPLETED
        )
        if monitor in done:
            await monitor
        return await worker
    finally:
        worker.cancel()
        monitor.cancel()
        await asyncio.gather(worker, monitor, return_exceptions=True)


def install(app, settings, store, origins, limits, stt: Recognizer, tts: Speaker):
    @app.websocket("/api/speech")
    async def speech(ws: WebSocket):
        if (
            (settings.hosted and ws.url.scheme != "wss")
            or ws.headers.get("origin") not in origins
            or not limits.allow(("ws", ws.client.host), 20)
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
                if x.rate and settings.stt in ("gemini", "scribe"):
                    if settings.stt == "scribe" and x.rate != 16000:
                        return await ws.close(1008)

                    input_complete = asyncio.Event()

                    async def frames():
                        total = 0
                        check = time.monotonic() + 1
                        while True:
                            part = await ws.receive_bytes()
                            if not part:
                                break
                            total += len(part)
                            if len(part) > 65536 or total > x.rate * 60:
                                raise InvalidAudio(1009)
                            if len(part) % 2:
                                raise InvalidAudio(1003)
                            if time.monotonic() >= check:
                                await authorize()
                                check = time.monotonic() + 1
                            yield part
                        if not total:
                            raise InvalidAudio(1003)
                        await authorize()
                        input_complete.set()

                    async def partial(text):
                        await ws.send_json({"partial": True, "text": text})

                    if not limits.allow("provider", settings.provider_calls_per_minute):
                        return await ws.close(1013)
                    metrics.current.set({})
                    if settings.stt == "scribe":
                        result = await connected(
                            ws,
                            stt.recognize(frames(), c.language, partial),
                            input_complete,
                        )
                    else:
                        data = bytearray()
                        async for part in frames():
                            data.extend(part)
                        result = await connected(
                            ws, stt.transcribe(bytes(data), x.rate, c.language)
                        )
                    await authorize()
                    usage = metrics.current.get()
                    await ws.send_json(
                        {**result.model_dump(), **({"metrics": usage} if usage else {})}
                    )
                elif not x.rate and settings.tts == "elevenlabs" and c.history:
                    if not limits.allow("provider", settings.provider_calls_per_minute):
                        return await ws.close(1013)

                    async def play():
                        deadline = time.monotonic() + 1
                        total = 0
                        start = time.monotonic()
                        async for part in tts.stream(c.history[-1].reply, c.language):
                            if not total:
                                logging.getLogger("uvicorn.error").info(
                                    '{"elevenlabs_first_audio_ms":%.2f,"characters":%d}',
                                    1000 * (time.monotonic() - start),
                                    len(c.history[-1].reply),
                                )
                            total += len(part)
                            if total > 24000 * 2 * 45:
                                raise ValueError("Audio too long")
                            if time.monotonic() >= deadline:
                                await authorize()
                                deadline = time.monotonic() + 1
                            await ws.send_bytes(part)

                    await connected(ws, play())
                else:
                    return await ws.close(1008)
                await ws.close()
        except InvalidAudio as error:
            await ws.close(error.args[0])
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
