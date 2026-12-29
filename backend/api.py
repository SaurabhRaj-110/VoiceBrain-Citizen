import logging
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from starlette.concurrency import run_in_threadpool
from .models import Case, Change, Revision, Start, Turn, Preferences
from .contracts import Cases, LanguageModel
from . import workflow as flow


def routes(store: Cases, identity, s, pack, model: LanguageModel):
    api = APIRouter(prefix="/api/cases")
    user = Depends(identity)

    def commit(owner, c):
        store.save(owner, c)
        return flow.view(c, pack)

    @api.get("")
    def recent(owner=user):
        return store.recent(owner)

    @api.post("", status_code=201)
    def start(x: Start, owner=user):
        c = Case(**x.model_dump())
        store.create(owner, c)
        return flow.view(c, pack)

    @api.get("/{id}")
    def read(id: UUID, owner=user):
        return flow.view(store.get(owner, id), pack)

    @api.delete("/{id}", status_code=204)
    def delete(id: UUID, owner=user):
        store.delete(owner, id)

    @api.post("/{id}/preferences")
    def preferences(id: UUID, x: Preferences, owner=user):
        c = store.get(owner, id, x.revision)
        c.consent = x.consent
        if c.language != x.language:
            c.language = x.language
            if c.intent:
                c.intent = flow.localize(pack.pathway.name, flow.language(c))
                refs = flow.questions(c, pack)[:1]
                flow.record(
                    c,
                    pack,
                    "Language",
                    flow.prompt(c, pack),
                    refs,
                    "language",
                    ask=False,
                )
        return commit(owner, c)

    @api.post("/{id}/turn")
    async def turn(id: UUID, x: Turn, owner=user):
        c = await run_in_threadpool(store.get, owner, id, x.revision)
        plan = None
        engine = "rules"
        if s.ai and c.consent and not flow.guard(x, pack):
            try:
                plan = await model.interpret(c, pack, x.text)
                engine = "gemini"
            except Exception as exc:
                logging.getLogger("uvicorn.error").warning(
                    '{"fallback":"rules","error":"%s"}', type(exc).__name__
                )
                engine = "fallback"
        flow.respond(c, pack, x, plan, engine)
        return await run_in_threadpool(commit, owner, c)

    @api.post("/{id}/change")
    def change(id: UUID, x: Change, owner=user):
        c = store.get(owner, id, x.revision)
        flow.revise(c, pack, x)
        return commit(owner, c)

    @api.post("/{id}/review")
    async def review(id: UUID, x: Revision, owner=user):
        c = await run_in_threadpool(store.get, owner, id, x.revision)
        if flow.stage(c, pack) != "review":
            raise HTTPException(409, "Review all required answers.")
        keys = [r.key for r in flow.active(c, pack)]
        engine = "rules"
        if s.ai and c.consent:
            try:
                keys = await model.outline(c, pack, keys)
                engine = "gemini"
            except Exception:
                engine = "fallback"
        flow.finish(c, pack, keys, engine)
        return await run_in_threadpool(commit, owner, c)

    @api.get("/{id}/export")
    def export(id: UUID, owner=user):
        return Response(
            flow.export(store.get(owner, id), pack),
            media_type="text/markdown",
            headers={"Content-Disposition": "attachment; filename=voicebrain-case.md"},
        )

    return api
