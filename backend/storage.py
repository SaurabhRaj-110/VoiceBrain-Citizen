import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException

from .models import Case


class Store:
    def __init__(self, path: Path, digest: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path, self.digest = path, digest
        with closing(self.connect()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS cases(
              id TEXT PRIMARY KEY, pack TEXT NOT NULL, revision INTEGER NOT NULL,
              state TEXT NOT NULL, updated TEXT DEFAULT CURRENT_TIMESTAMP)""")

    def connect(self):
        return sqlite3.connect(self.path, timeout=5, isolation_level=None)

    def create(self, case: Case):
        with closing(self.connect()) as db:
            db.execute(
                "INSERT INTO cases(id,pack,revision,state) VALUES(?,?,?,?)",
                (str(case.id), self.digest, 0, case.model_dump_json()),
            )

    def get(self, id: UUID, revision: int | None = None):
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT state,pack,revision FROM cases WHERE id=?", (str(id),)
            ).fetchone()
        if not row:
            raise HTTPException(404, "Case not found")
        if row[1] != self.digest:
            raise HTTPException(409, "Source pack changed. Start a new case.")
        if revision is not None and revision != row[2]:
            raise HTTPException(409, "Refresh to see the latest case.")
        return Case.model_validate_json(row[0])

    def save(self, case: Case):
        old = case.revision
        case.revision += 1
        with closing(self.connect()) as db:
            changed = db.execute(
                """UPDATE cases SET revision=?, state=?, updated=CURRENT_TIMESTAMP
             WHERE id=? AND revision=? AND pack=?""",
                (case.revision, case.model_dump_json(), str(case.id), old, self.digest),
            ).rowcount
        if not changed:
            raise HTTPException(409, "Case changed. Refresh before editing.")

    def delete(self, id: UUID):
        with closing(self.connect()) as db:
            db.execute("DELETE FROM cases WHERE id=?", (str(id),))
