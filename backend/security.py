"""Session boundary and bounded ASGI request streams."""

import secrets
import time
from threading import BoundedSemaphore, Lock

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from .models import Login, PasswordChange

COOKIE = "vb_session"


def failure(code, message):
    return JSONResponse(
        {"error": {"status": code, "message": message}},
        status_code=code,
        headers={"Cache-Control": "no-store"},
    )


class Limits:
    def __init__(self):
        self.minute = 0
        self.count = {}
        self.lock = Lock()

    def allow(self, key, limit):
        now = int(time.monotonic() / 60)
        with self.lock:
            if now != self.minute:
                self.count.clear()
                self.minute = now
            if key not in self.count and len(self.count) >= 10000:
                return False
            self.count[key] = self.count.get(key, 0) + 1
            return self.count[key] <= limit


class Boundary:
    def __init__(self, app, origins, limits, rate, hosted):
        self.hosted = hosted
        self.app, self.origins, self.limits, self.rate = app, origins, limits, rate

    async def __call__(self, scope, receive, send):
        if self.hosted and scope["type"] == "http" and scope.get("scheme") != "https":
            return await failure(403, "HTTPS required")(scope, receive, send)
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            return await self.app(scope, receive, send)
        req = Request(scope)
        host = req.client.host if req.client else "unknown"
        if (
            req.headers.get("origin") not in [None, *self.origins]
            or req.headers.get("sec-fetch-site") == "cross-site"
        ):
            return await failure(403, "Origin denied")(scope, receive, send)
        path = scope["path"]
        if not self.limits.allow(("http", host), self.rate) or (
            path.startswith("/api/auth/") and not self.limits.allow(("login", host), 15)
        ):
            return await failure(429, "Please wait a minute and retry.")(
                scope, receive, send
            )
        if req.method == "POST":
            upload = path == "/api/document"
            if (
                not upload
                and req.headers.get("content-type", "").split(";")[0]
                != "application/json"
            ):
                return await failure(415, "JSON required")(scope, receive, send)
            limit = 5 * 1024 * 1024 if upload else 8192
            body = bytearray()
            while True:
                event = await receive()
                if event["type"] == "http.disconnect":
                    return
                chunk = event.get("body", b"")
                if len(body) + len(chunk) > limit:
                    return await failure(413, "Request too large")(scope, receive, send)
                body.extend(chunk)
                if not event.get("more_body"):
                    break
            sent = False

            async def replay():
                nonlocal sent
                if sent:
                    return await receive()
                sent = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            return await self.app(scope, replay, send)
        return await self.app(scope, receive, send)


def sessions(store, settings):
    router = APIRouter(prefix="/api")
    hasher = PasswordHasher()
    workers = BoundedSemaphore(2)
    dummy = hasher.hash(secrets.token_hex(16))

    def identity(request: Request):
        return store.identity(request.cookies.get(COOKIE, ""))[0]

    def issue(request, response, owner, name, password_hash=None):
        if COOKIE in request.cookies:
            store.revoke(request.cookies[COOKIE])
        ttl = settings.session_hours * 3600
        response.set_cookie(
            COOKIE,
            store.issue(owner, ttl, password_hash),
            max_age=ttl,
            httponly=True,
            secure=settings.secure_cookie,
            samesite="strict",
            path="/",
        )
        return {"username": name, "guest": not name}

    @router.get("/session")
    def status(request: Request):
        try:
            _, name = store.identity(request.cookies.get(COOKIE, ""))
            return {"username": name, "guest": not name}
        except HTTPException:
            return {"username": None, "guest": False}

    @router.post("/auth/guest")
    def guest(request: Request, response: Response):
        if settings.require_account:
            raise HTTPException(403, "Account required")
        return issue(request, response, "guest:" + secrets.token_urlsafe(24), None)

    @router.post("/auth/register")
    def register(x: Login, request: Request, response: Response):
        name = x.username.lower()
        with workers:
            owner, password_hash = store.account(name, hasher.hash(x.password))
        return issue(request, response, owner, name, password_hash)

    @router.post("/auth/login")
    def login(x: Login, request: Request, response: Response):
        name = x.username.lower()
        row = store.account(name)
        try:
            with workers:
                hasher.verify(row[1] if row else dummy, x.password)
        except VerificationError:
            raise HTTPException(401, "Invalid credentials")
        if not row:
            raise HTTPException(401, "Invalid credentials")
        return issue(request, response, row[0], name, row[1])

    @router.post("/auth/password", status_code=204)
    def password(x: PasswordChange, request: Request, response: Response):
        owner, name = store.identity(request.cookies.get(COOKIE, ""))
        if not name:
            raise HTTPException(403, "Account required")
        row = store.account(name)
        with workers:
            try:
                hasher.verify(row[1], x.current)
            except VerificationError:
                raise HTTPException(401, "Invalid credentials")
            if x.current == x.replacement:
                raise HTTPException(422, "Choose a different password")
            new_hash = hasher.hash(x.replacement)
        store.rotate_password(owner, row[1], new_hash)
        response.delete_cookie(
            COOKIE,
            path="/",
            secure=settings.secure_cookie,
            httponly=True,
            samesite="strict",
        )

    @router.delete("/session", status_code=204)
    def logout(request: Request, response: Response):
        store.revoke(request.cookies.get(COOKIE, ""))
        response.delete_cookie(
            COOKIE,
            path="/",
            secure=settings.secure_cookie,
            httponly=True,
            samesite="strict",
        )

    return router, identity
