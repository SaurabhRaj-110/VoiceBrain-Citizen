import io
import json
import hashlib
import shutil
import pytest
from PIL import Image, ImageDraw, ImageFont
from fastapi.testclient import TestClient
from backend.config import ROOT, Settings
from backend.main import create_app
from backend.documents import extract, chunks
from backend.pack import Pack, load_pack
from backend.models import Case, Turn, Plan
from backend import workflow as w

pack = load_pack("", "prayagraj")


def say(c, t, plan=None):
    w.respond(c, pack, Turn(revision=0, text=t), plan)
    return c.history[-1]


def test_provenance():
    for refs in pack.evidence.values():
        for ref in refs:
            source = ROOT / "data/prayagraj" / (ref["source"] + ".txt")
            assert ref["url"].startswith("https://www.gplp.up.gov.in/")
            assert ref["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
            assert ref["text"] in source.read_text("utf8")
            assert (
                ref["status"] == "source_checked"
                and ref["page"] is None
                and ref["checked"]
            )
    assert "identity" in [r.key for r in pack.retrieve("identity proof")]
    assert len(list(chunks("word " * 330))) == 4


def test_wrong_status(tmp_path):
    target = tmp_path / "pack"
    shutil.copytree(ROOT / "data/prayagraj", target)
    src = target / "manifest.json"
    data = json.loads(src.read_text("utf8"))
    data["documents"][0]["status"] = "approved"
    src.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Verification"):
        Pack(target)


@pytest.mark.parametrize("lang", ["en", "hi", "hi-en"])
def test_followup_correction(lang):
    c = Case(language=lang)
    say(c, "join the library")
    say(c, "yes")
    assert say(c, "why?").references[0] == "address"
    say(c, "no")
    say(c, "yes")
    assert w.stage(c, pack) == "review"
    w.finish(c, pack, list(c.values), "rules")
    assert "0532-2460197" in w.export(c, pack)
    say(c, "Actually I have address proof")
    assert c.pending["address"] == "yes" and not c.final
    say(c, "yes")
    assert c.values["address"] == "yes"
    assert say(c, "how much is the late fee?").decision == "absent"
    assert say(c, "I have just one photo").changes == {"photos": "no"}
    assert say(c, "what about the registration fee?").references[0] == "fee"


def test_low_confidence_model():
    c = Case()
    p = Plan(
        intent="journey",
        evidence="library",
        topic="join",
        style="plain",
        confidence=0.4,
        findings=[],
    )
    assert say(c, "library", p).decision == "clarify" and not c.intent
    assert say(c, "join the Delhi library").decision == "outside"


def test_upload_is_not_evidence(tmp_path):
    settings = Settings(
        _env_file=None,
        database=tmp_path / "test.db",
        live_ai=False,
        approved_pack_sha256="",
    )
    with TestClient(create_app(settings)) as t:
        t.post("/api/auth/guest", json={})
        data = {
            "title": "Public notice",
            "sections": [
                {"heading": "Photos", "text": "<script>untrusted</script> New fee 555"}
            ],
        }
        r = t.post("/api/document", json=data)
        assert r.status_code == 200 and r.json()["status"] == "unverified"
        assert "Photos" in r.json()["pages"][0]["preview"]
        assert (
            t.post(
                "/api/document",
                content=b"bad",
                headers={"Content-Type": "application/pdf"},
            ).status_code
            == 422
        )
        assert (
            t.post(
                "/api/document",
                content=b"x" * 5242881,
                headers={"Content-Type": "text/plain"},
            ).status_code
            == 413
        )
        assert b"untrusted" not in settings.database.read_bytes()
        assert "₹100" in say(Case(), "registration fee").reply


@pytest.mark.skipif(
    not shutil.which("tesseract"), reason="Local OCR executable required"
)
@pytest.mark.parametrize("kind,fmt", [("png", "PNG"), ("pdf", "PDF")])
def test_ocr(kind, fmt):
    im = Image.new("RGB", (1100, 280), "white")
    ImageDraw.Draw(im).text(
        (40, 55),
        "Library registration",
        fill="black",
        font=ImageFont.load_default(size=68),
    )
    buf = io.BytesIO()
    im.save(buf, format=fmt)
    result = list(extract(buf.getvalue(), kind))
    assert result[0][1] and "library" in result[0][0].lower()


def test_no_unsupported_age_or_identity_guidance():
    for text in (
        "age limit for a library card?",
        "कितनी उम्र चाहिए?",
        "can I use aadhaar?",
    ):
        c = Case()
        e = say(c, text)
        assert e.decision in {"absent", "unlisted"} and e.references == ["contact"]
        assert not c.intent and not c.values


def test_foreign_content_cannot_become_a_proposal():
    c = Case()
    say(c, "join the library")
    plan = Plan(
        intent="answer",
        topic="identity",
        style="plain",
        evidence="certain",
        confidence=0.99,
        findings=[{"key": "identity", "span": "have my ID", "value": "yes"}],
    )
    say(c, "certain", plan)
    assert not c.pending and not c.values
    say(c, "haan")
    assert c.values == {"identity": "yes"}
