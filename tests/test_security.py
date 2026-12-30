import secrets
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.main import Settings, create_app
from backend.security import COOKIE


@pytest.fixture
def config(tmp_path):
    return Settings(
        _env_file=None,
        service="prayagraj",
        database=tmp_path / "private.db",
        live_ai=False,
        approved_pack_sha256="",
    )


def guest(t):
    assert t.post("/api/auth/guest", json={}).status_code == 200


def test_auth(config):
    config.require_account = True
    password = secrets.token_urlsafe(20)
    fields = {"username": "member", "password": password}
    with TestClient(create_app(config)) as t:
        assert t.post("/api/cases", json={}).status_code == 401
        assert t.post("/api/auth/guest", json={}).status_code == 403
        resp = t.post("/api/auth/register", json=fields)
        assert (
            "httponly" in resp.headers["set-cookie"].lower()
            and "samesite=strict" in resp.headers["set-cookie"].lower()
        )
        session = t.cookies[COOKIE]
        case = t.post("/api/cases", json={}).json()
        assert t.delete("/api/session").status_code == 204
        assert (
            t.get("/api/cases", headers={"Cookie": COOKIE + "=" + session}).status_code
            == 401
        )
        assert (
            t.post(
                "/api/auth/login", json={**fields, "password": password + "a"}
            ).status_code
            == 401
        )
        assert t.post("/api/auth/login", json=fields).status_code == 200
        assert t.cookies[COOKIE] != session
        assert t.get("/api/cases").json()[0]["id"] == case["id"]
        assert password.encode() not in config.database.read_bytes()
        assert session.encode() not in config.database.read_bytes()


def test_authorization(config):
    app = create_app(config)
    with TestClient(app) as a, TestClient(app) as b:
        guest(a)
        guest(b)
        id = a.post("/api/cases", json={"consent": True}).json()["id"]
        path = "/api/cases/" + id
        assert b.get("/api/cases").json() == []
        assert b.get(path).status_code == b.get(path + "/export").status_code == 404
        for endpoint, fields in [
            ("turn", {"text": "library card"}),
            ("change", {"field": "identity", "value": "no"}),
            ("review", {}),
            ("preferences", {"language": "hi", "consent": True}),
        ]:
            assert (
                b.post(
                    path + "/" + endpoint, json={"revision": 0, **fields}
                ).status_code
                == 404
            )
        assert b.delete(path).status_code == 404
        assert a.get(path).status_code == 200
        with b.websocket_connect(
            "/api/speech", headers={"origin": "http://localhost:8000"}
        ) as ws:
            ws.send_json({"case": id, "revision": 0})
            assert ws.receive()["code"] == 1008


def test_boundaries(config):
    config.requests_per_minute = 3
    with TestClient(create_app(config)) as t:
        assert t.get("/health").is_success and t.get("/ready").is_success
        assert (
            t.get(
                "/api/config", headers={"origin": "https://untrusted.invalid"}
            ).status_code
            == 403
        )
        assert t.post("/api/cases", json={"x": "x" * 8200}).status_code == 413
        assert t.post("/api/cases", content="{}").status_code == 415
        r = t.post("/api/auth/login", json={"password": "DoNotEcho"})
        assert r.status_code == 422 and "DoNotEcho" not in r.text
        assert t.get("/api/config").status_code == 429


def test_retention_and_write_race(config):
    app = create_app(config)
    store = app.state.store
    with TestClient(app) as t:
        guest(t)
        owner = store.identity(t.cookies[COOKIE])[0]
        id = t.post("/api/cases", json={}).json()["id"]
        left = store.get(owner, id)
        right = store.get(owner, id)

        def save(c):
            try:
                store.save(owner, c)
                return 200
            except HTTPException as exc:
                return exc.status_code

        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(save, [left, right])) == [200, 409]
        with closing(store.connect()) as db:
            db.execute("UPDATE cases SET updated=datetime('now','-91 days')")
        assert t.get("/api/cases/" + id).status_code == 404
        store.purge()
        with closing(store.connect()) as db:
            assert db.execute("SELECT count(*) FROM cases").fetchone()[0] == 0


def test_consent_and_privacy(config):
    config.live_ai = True
    config.gemini_api_key = secrets.token_hex(20)
    config.stt_provider = "gemini"
    app = create_app(config)
    app.state.providers.interpret = AsyncMock(side_effect=TimeoutError())
    app.state.providers.transcribe = AsyncMock()
    with TestClient(app) as t:
        guest(t)
        id = t.post("/api/cases", json={}).json()["id"]
        path = "/api/cases/" + id
        with t.websocket_connect(
            "/api/speech", headers={"origin": "http://localhost:8000"}
        ) as ws:
            ws.send_json({"case": id, "revision": 0, "rate": 16000})
            assert ws.receive()["code"] == 1008
        app.state.providers.transcribe.assert_not_called()
        t.post(path + "/turn", json={"revision": 0, "text": "library pass"})
        t.post(
            path + "/preferences",
            json={"revision": 1, "language": "hi-en", "consent": True},
        )
        r = t.post(
            path + "/turn", json={"revision": 2, "text": "my phone is 9876543210"}
        )
        assert "9876543210" not in r.text
        app.state.providers.interpret.assert_not_called()
        r = t.post(path + "/turn", json={"revision": 3, "text": "haan"})
        assert r.json()["history"][-1]["engine"] == "fallback"
        assert r.json()["values"]["identity"] == "yes"
        app.state.providers.interpret.assert_awaited_once()


def test_require_account_invalidates_guest(config):
    with TestClient(create_app(config)) as t:
        guest(t)
        case = t.post("/api/cases", json={}).json()
        token = t.cookies[COOKIE]
    config.require_account = True
    with TestClient(create_app(config)) as t:
        t.cookies.set(COOKIE, token)
        assert t.get("/api/cases/" + case["id"]).status_code == 401
        assert not t.get("/api/session").json()["guest"]


def test_legacy_ownerless_records(config):
    import sqlite3

    with closing(sqlite3.connect(config.database)) as db:
        db.execute(
            "CREATE TABLE cases(id TEXT PRIMARY KEY,pack TEXT,revision INTEGER,state TEXT,updated TEXT DEFAULT CURRENT_TIMESTAMP)"
        )
        db.execute(
            "INSERT INTO cases(id,state) VALUES('69b3dcec-77c2-4442-8f83-13c37b0c902f','{}')"
        )
        db.commit()
    with TestClient(create_app(config)) as t:
        guest(t)
        assert t.get("/api/cases").json() == []
        assert (
            t.get("/api/cases/69b3dcec-77c2-4442-8f83-13c37b0c902f").status_code == 404
        )


def test_invalid_audio_and_revoked_socket(config):
    config.live_ai = True
    config.stt_provider = "gemini"
    config.gemini_api_key = secrets.token_hex(16)
    app = create_app(config)
    app.state.providers.transcribe = AsyncMock()
    with TestClient(app) as t:
        guest(t)
        case = t.post("/api/cases", json={"consent": True}).json()["id"]
        for buf, expected in [
            (bytes(65537), 1009),
            (b"x", 1003),
            (b"", 1003),
            (bytes(8), 1008),
        ]:
            with t.websocket_connect(
                "/api/speech", headers={"origin": "http://localhost:8000"}
            ) as ws:
                ws.send_json({"case": case, "revision": 0, "rate": 16000})
                ws.send_bytes(buf)
                if expected == 1008:
                    assert t.post(
                        f"/api/cases/{case}/preferences",
                        json={"revision": 0, "language": "en", "consent": False},
                    ).is_success
                if buf and expected != 1009:
                    ws.send_bytes(b"")
                assert ws.receive()["code"] == expected
    app.state.providers.transcribe.assert_not_called()


def test_hosted_policy(config):
    config.hosted = True
    with pytest.raises(ValueError, match="Hosted"):
        create_app(config)
    config.origins = "https://testserver"
    config.require_account = config.secure_cookie = True
    app = create_app(config)
    with TestClient(app) as http:
        assert http.get("/api/config").status_code == 403
    with TestClient(app, base_url="https://testserver") as https:
        r = https.post(
            "/api/auth/register",
            json={"username": "alpha", "password": secrets.token_urlsafe(20)},
        )
        assert (
            "Secure" in r.headers["set-cookie"]
            and "Strict-Transport-Security" in r.headers
        )


def test_password_revoke_every_session(config):
    app = create_app(config)
    old, new = secrets.token_urlsafe(25), secrets.token_urlsafe(25)
    with TestClient(app) as a, TestClient(app) as b:
        credentials = {"username": "beta", "password": old}
        a.post("/api/auth/register", json=credentials).raise_for_status()
        b.post("/api/auth/login", json=credentials).raise_for_status()
        assert (
            a.post(
                "/api/auth/password", json={"current": new, "replacement": old}
            ).status_code
            == 401
        )
        assert (
            a.post(
                "/api/auth/password", json={"current": old, "replacement": new}
            ).status_code
            == 204
        )
        assert b.get("/api/cases").status_code == 401
        assert b.post("/api/auth/login", json=credentials).status_code == 401
        assert b.post(
            "/api/auth/login", json={**credentials, "password": new}
        ).is_success


def test_spending_cutoff(config):
    config.live_ai = True
    config.gemini_api_key = secrets.token_hex(20)
    config.provider_calls_per_minute = 0
    app = create_app(config)
    app.state.providers.interpret = AsyncMock()
    with TestClient(app) as t:
        guest(t)
        case = t.post("/api/cases", json={"consent": True}).json()
        r = t.post(
            "/api/cases/" + case["id"] + "/turn",
            json={"revision": 0, "text": "library card"},
        )
        assert r.json()["history"][0]["engine"] == "fallback"
    app.state.providers.interpret.assert_not_called()
