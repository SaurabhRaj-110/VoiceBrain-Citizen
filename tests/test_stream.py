import base64
import secrets
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from backend.main import Settings, create_app


class Connection:
    def __init__(self):
        self.events = {}
        self.close = AsyncMock()

    def on(self, event, handler):
        self.events[event.value] = handler

    async def send(self, data):
        assert base64.b64decode(data["audio_base_64"]) == bytes(2048)
        self.events["partial_transcript"]({"text": "मुझे library"})

    async def commit(self):
        self.events["committed_transcript"]({"text": "मुझे library card चाहिए"})


def test_scribe_before_end(tmp_path):
    s = Settings(
        _env_file=None,
        database=tmp_path / "s.db",
        live_ai=True,
        stt_provider="scribe",
        elevenlabs_api_key=secrets.token_hex(20),
    )
    app = create_app(s)
    conn = Connection()
    connect = AsyncMock(return_value=conn)
    app.state.providers.eleven = SimpleNamespace(
        speech_to_text=SimpleNamespace(realtime=SimpleNamespace(connect=connect))
    )
    with TestClient(app) as t:
        t.post("/api/auth/guest", json={})
        c = t.post("/api/cases", json={"consent": True, "language": "hi-en"}).json()
        with t.websocket_connect(
            "/api/speech", headers={"Origin": "http://localhost:8000"}
        ) as ws:
            ws.send_json({"case": c["id"], "revision": 0, "rate": 16000})
            ws.send_bytes(bytes(2048))
            assert ws.receive_json() == {"partial": True, "text": "मुझे library"}
            ws.send_bytes(b"")
            assert ws.receive_json() == {
                "text": "मुझे library card चाहिए",
                "unclear": False,
            }
        assert "language_code" not in connect.await_args.args[0]
        conn.close.assert_awaited_once()
        assert t.get("/api/cases/" + c["id"]).json()["revision"] == 0


def test_abandoned_final_result_cancels_worker():
    import asyncio
    import pytest
    from fastapi import WebSocketDisconnect
    from backend.speech import connected

    async def scenario():
        canceled = asyncio.Event()
        end = asyncio.Event()

        async def waiting():
            try:
                end.set()
                await asyncio.Event().wait()
            finally:
                canceled.set()

        socket = SimpleNamespace(
            receive=AsyncMock(return_value={"type": "websocket.disconnect"})
        )
        with pytest.raises(WebSocketDisconnect):
            await asyncio.wait_for(connected(socket, waiting(), end), 2)
        assert canceled.is_set()

    asyncio.run(scenario())
