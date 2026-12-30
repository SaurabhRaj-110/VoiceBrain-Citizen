"""Owner-scoped SQLite records. Pre-v2 cases are quarantined, never claimed by ID."""

import hashlib
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException

from .models import Case


def digest(token: str):
    return hashlib.sha256(token.encode()).hexdigest()


class Store:
    def __init__(self, path: Path, pack: str, days=7, require_account=False):
        self.require_account = require_account
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path, self.pack, self.days = path, pack, days
        with closing(self.connect()) as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS cases(
             id TEXT PRIMARY KEY, pack TEXT NOT NULL, revision INTEGER NOT NULL,
             state TEXT NOT NULL, updated TEXT DEFAULT CURRENT_TIMESTAMP, owner TEXT);
             CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY, name TEXT UNIQUE, password TEXT NOT NULL);
             CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, owner TEXT NOT NULL, expires INTEGER NOT NULL);
             CREATE INDEX IF NOT EXISTS owner_sessions ON sessions(owner);
             CREATE INDEX IF NOT EXISTS expires_at ON sessions(expires);""")
            if "owner" not in {x[1] for x in db.execute("PRAGMA table_info(cases)")}:
                db.execute("ALTER TABLE cases ADD COLUMN owner TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS by_owner ON cases(owner,updated)")

    def connect(self):
        db = sqlite3.connect(self.path, timeout=3, isolation_level=None)
        db.execute("PRAGMA secure_delete=ON")
        return db

    def purge(self):
        with closing(self.connect()) as db:
            db.execute("DELETE FROM sessions WHERE expires<=?", (int(time.time()),))
            db.execute(
                "DELETE FROM cases WHERE owner IS NOT NULL AND updated <= datetime('now',?)",
                (f"-{self.days} days",),
            )
            db.execute(
                "DELETE FROM cases WHERE owner LIKE 'guest:%' AND NOT EXISTS(SELECT 1 FROM sessions WHERE sessions.owner=cases.owner)"
            )

    def account(self, name, password=None):
        with closing(self.connect()) as db:
            if password:
                try:
                    db.execute(
                        "INSERT INTO accounts VALUES(?,?,?)",
                        (str(uuid4()), name, password),
                    )
                except sqlite3.IntegrityError:
                    raise HTTPException(409, "Account unavailable")
            return db.execute(
                "SELECT id,password FROM accounts WHERE name=?", (name,)
            ).fetchone()

    def issue(self, owner, seconds, password_hash=None):
        token = secrets.token_urlsafe(32)
        with closing(self.connect()) as db:
            if password_hash:
                if not db.execute(
                    "INSERT INTO sessions SELECT ?,id,? FROM accounts WHERE id=? AND password=?",
                    (digest(token), int(time.time()) + seconds, owner, password_hash),
                ).rowcount:
                    raise HTTPException(401, "Sign in again")
                return token
            db.execute(
                "INSERT INTO sessions VALUES(?,?,?)",
                (digest(token), owner, int(time.time()) + seconds),
            )
        return token

    def identity(self, token):
        with closing(self.connect()) as db:
            row = db.execute(
                """SELECT owner,name FROM sessions LEFT JOIN accounts ON owner=accounts.id
                WHERE token=? AND expires>?""",
                (digest(token), int(time.time())),
            ).fetchone()
        if not row or (self.require_account and not row[1]):
            raise HTTPException(401, "Session expired. Sign in or start again.")
        return row

    def revoke(self, token):
        with closing(self.connect()) as db:
            db.execute("DELETE FROM sessions WHERE token=?", (digest(token),))
        self.purge()

    def recent(self, owner):
        with closing(self.connect()) as db:
            return [
                {"id": id, "updated": date, "final": bool(final)}
                for id, date, final in db.execute(
                    """SELECT id,updated,json_extract(state,'$.final') FROM cases WHERE owner=? AND pack=?
                AND updated>datetime('now',?) ORDER BY updated DESC LIMIT 30""",
                    (owner, self.pack, f"-{self.days} days"),
                )
            ]

    def create(self, owner, case: Case):
        with closing(self.connect()) as db:
            db.execute(
                "INSERT INTO cases(id,pack,revision,state,owner) VALUES(?,?,?,?,?)",
                (str(case.id), self.pack, 0, case.model_dump_json(), owner),
            )

    def get(self, owner, id: UUID, revision: int | None = None):
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT state,pack,revision FROM cases WHERE id=? AND owner=? AND updated>datetime('now',?)",
                (str(id), owner, f"-{self.days} days"),
            ).fetchone()
        if not row:
            raise HTTPException(404, "Case not found")
        if row[1] != self.pack:
            raise HTTPException(409, "Source pack changed. Start a new case.")
        if revision is not None and revision != row[2]:
            raise HTTPException(409, "Refresh to see the latest case.")
        return Case.model_validate_json(row[0])

    def save(self, owner, case: Case):
        old = case.revision
        case.revision += 1
        with closing(self.connect()) as db:
            changed = db.execute(
                """UPDATE cases SET revision=?,state=?,updated=CURRENT_TIMESTAMP
             WHERE id=? AND owner=? AND revision=? AND pack=?""",
                (
                    case.revision,
                    case.model_dump_json(),
                    str(case.id),
                    owner,
                    old,
                    self.pack,
                ),
            ).rowcount
        if not changed:
            raise HTTPException(409, "Case changed. Refresh before editing.")

    def delete(self, owner, id: UUID):
        with closing(self.connect()) as db:
            if not db.execute(
                "DELETE FROM cases WHERE id=? AND owner=?", (str(id), owner)
            ).rowcount:
                raise HTTPException(404, "Case not found")

    def rotate_password(self, owner, old_hash, new_hash):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute(
                "UPDATE accounts SET password=? WHERE id=? AND password=?",
                (new_hash, owner, old_hash),
            ).rowcount:
                raise HTTPException(409, "Credentials changed. Sign in again.")
            db.execute("DELETE FROM sessions WHERE owner=?", (owner,))
