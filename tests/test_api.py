import json
import secrets
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.main import Settings, create_app


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        database=tmp_path / "cases.db",
        approved_pack_sha256="",
        live_ai=False,
        service="fixture",
    )


def test_api(settings):
    with TestClient(create_app(settings)) as t:
        t.post("/api/auth/guest", json={})
        cookies = t.cookies
        root = "/api/cases/" + t.post("/api/cases", json={}).json()["id"]
        assert t.get(root + "/export").status_code == 409
        assert (
            t.post(root + "/turn", json={"text": "  ", "revision": 0}).status_code
            == 422
        )
        assert (
            t.post(
                root + "/change",
                json={"field": "borrow", "value": "yes", "revision": 0},
            ).status_code
            == 422
        )
        for i, text in enumerate(["reading room pass", "no", "yes"]):
            assert (
                t.post(root + "/turn", json={"revision": i, "text": text}).status_code
                == 200
            )
        assert t.post(root + "/review", json={"revision": 0}).status_code == 409
        assert t.post(root + "/review", json={"revision": 3}).json()["final"]
    with TestClient(create_app(settings)) as t:
        t.cookies.update(cookies)
        assert t.get(root).json()["stage"] == "next"
        assert "Mock preparation summary" in t.get(root + "/export").text
        assert t.delete(root).status_code == 204
        assert t.get(root).status_code == 404


def test_websocket(settings):
    with TestClient(create_app(settings)) as t:
        t.post("/api/auth/guest", json={})
        assert t.get("/api/config").json()["demo"]
        with (
            pytest.raises(WebSocketDisconnect),
            t.websocket_connect(
                "/api/speech", headers={"origin": "https://foreign.invalid"}
            ),
        ):
            pass
        with t.websocket_connect(
            "/api/speech", headers={"origin": "http://localhost:8000"}
        ) as ws:
            ws.send_json({"text": "arbitrary"})
            assert ws.receive()["code"] == 1008


def test_speech_and_gemini(settings):
    settings.live_ai = True
    settings.gemini_api_key = secrets.token_urlsafe(16)
    settings.elevenlabs_api_key = secrets.token_urlsafe(16)
    settings.stt_provider = "gemini"
    settings.tts_provider = "elevenlabs"
    app = create_app(settings)
    providers = app.state.providers

    async def frames(**kw):
        assert kw["output_format"] == "pcm_24000" and "practice desk" in kw["text"]
        yield b"\x01"
        yield b"\x00"

    providers.eleven = SimpleNamespace(text_to_speech=SimpleNamespace(stream=frames))

    def response(**kw):
        schema = kw["config"].response_json_schema["title"]
        if schema == "Transcript":
            wav = kw["contents"][1].inline_data.data
            assert wav.startswith(b"RIFF") and wav.endswith(b"\x12\x00")
            result = {"text": "library pass", "unclear": False}
        elif schema == "Outline":
            result = {"ordered_keys": ["bad"]}
        else:
            result = {
                "intent": "journey",
                "evidence": "library pass",
                "findings": [],
                "topic": "pass",
                "style": "plain",
            }
        return SimpleNamespace(text=json.dumps(result))

    call = AsyncMock(side_effect=response)
    providers.google = SimpleNamespace(
        models=SimpleNamespace(generate_content=call), aclose=AsyncMock()
    )
    with TestClient(app) as t:
        t.post("/api/auth/guest", json={})
        id = t.post("/api/cases", json={"consent": True}).json()["id"]
        root = "/api/cases/" + id
        with t.websocket_connect(
            "/api/speech", headers={"origin": "http://localhost:8000"}
        ) as ws:
            ws.send_json({"case": id, "revision": 0, "rate": 16000})
            ws.send_bytes(b"\x12\x00")
            ws.send_bytes(b"")
            transcript = ws.receive_json()
        data = t.post(
            root + "/turn", json={"text": transcript["text"], "revision": 0}
        ).json()
        assert data["history"][-1]["engine"] == "gemini"
        with t.websocket_connect(
            "/api/speech", headers={"origin": "http://localhost:8000"}
        ) as ws:
            ws.send_json({"case": id, "revision": 1})
            assert ws.receive_bytes() + ws.receive_bytes() == b"\x01\x00"
            assert ws.receive()["code"] == 1000
        call.side_effect = TimeoutError()
        for rev in (1, 2):
            turn = t.post(root + "/turn", json={"text": "no", "revision": rev}).json()
            assert turn["history"][-1]["engine"] == "fallback"
        call.side_effect = response
        assert (
            t.post(root + "/review", json={"revision": 3}).json()["history"][-1][
                "engine"
            ]
            == "fallback"
        )


def test_keys_stay_server_side(settings, tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    marker = secrets.token_urlsafe(24)
    local = tmp_path / ".env.local"
    local.write_text(
        f"GEMINI_API_KEY={marker}\nELEVENLABS_API_KEY={marker}\n", encoding="utf-8"
    )
    config = Settings(
        _env_file=local,
        database=settings.database,
        live_ai=False,
        service="fixture",
        approved_pack_sha256="",
    )
    assert config.gemini_api_key.get_secret_value() == marker
    assert config.elevenlabs_api_key.get_secret_value() == marker
    for key in ("gemini_api_key", "elevenlabs_api_key"):
        assert key not in config.model_dump()
    assert marker not in repr(config)
    assert marker not in config.model_dump_json()
    assert marker not in str(config.gemini_api_key)
    with TestClient(create_app(config)) as client:
        client.post("/api/auth/guest", json={})
        assert marker not in client.get("/api/config").text
        assert marker not in client.post("/api/cases", json={}).text
