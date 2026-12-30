import io
import shutil
import subprocess
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont, features
from pypdf import PdfWriter

from backend import workflow as w
from backend.config import Settings
from backend.documents import extract
from backend.main import create_app
from backend.models import Case, Turn
from backend.pack import load_pack

pilot = load_pack("", "prayagraj")


def say(c, text):
    w.respond(c, pilot, Turn(revision=c.revision, text=text))
    return c.history[-1]


@pytest.mark.parametrize(
    "lang,yes,why,no",
    [
        ("en", "yes", "why?", "no"),
        ("hi", "हाँ", "क्यों", "नहीं"),
        ("hi-en", "haan", "kyun", "nahi"),
    ],
)
def test_followup_repetition_and_contradiction(lang, yes, why, no):
    c = Case(language=lang)
    say(c, "join the library")
    say(c, yes)
    for _ in range(2):
        assert say(c, why).references[0] == "address"
        assert c.values == {"identity": "yes"}
    say(c, yes + " " + no)
    assert c.values["address"] == "unsure" and w.questions(c, pilot)[0] == "address"
    say(c, no)
    say(c, yes)
    w.finish(c, pilot, list(c.values), "rules")
    say(c, "actually no")
    assert c.pending == {"photos": "no"} and not c.final and not c.summary_order
    assert not any(e.decision == "final" for e in c.history)
    say(c, no)
    assert c.values["photos"] == "no"


def test_conflicting_spans():
    c = Case()
    say(c, "join the library")
    say(c, "I have address proof but I lost address proof")
    assert c.values["address"] == "unsure"


def test_docx_and_inputs(tmp_path):
    settings = Settings(_env_file=None, database=tmp_path / "test.db")
    with TestClient(create_app(settings)) as t:
        t.post("/api/auth/guest", json={})
        path = "/api/cases/" + t.post("/api/cases", json={}).json()["id"]
        assert t.get(path + "/export.docx").status_code == 409
        for i, text in enumerate(["library card", "yes", "no", "yes"]):
            t.post(path + "/turn", json=dict(text=text, revision=i)).raise_for_status()
        t.post(path + "/review", json=dict(revision=4)).raise_for_status()
        r = t.get(path + "/export.docx")
        assert "voicebrain-case.docx" in r.headers["content-disposition"]
        content = "\n".join(p.text for p in Document(io.BytesIO(r.content)).paragraphs)
        for label in (
            "Referral",
            "Missing documents",
            "Address proof",
            "Limitations",
            "Confirmed information",
            "Evidence",
            "Available documents",
            "Unconfirmed facts",
            "0532-2460197",
        ):
            assert label in content
        for mime, data in [
            ("text/plain", b""),
            ("application/json", b"{"),
            ("image/png", b"not a png"),
            ("text/plain", b"x\f" * 6),
        ]:
            assert (
                t.post(
                    "/api/document", content=data, headers={"Content-Type": mime}
                ).status_code
                == 422
            )
        sample = t.post(
            "/api/document?purpose=supporting",
            content="Example notice".encode(),
            headers={"Content-Type": "text/plain"},
        ).json()
        assert sample["purpose"] == "supporting" and sample["status"] == "unverified"
        assert t.get(path).json()["revision"] == 5
        t.post("/api/auth/guest", json={})
        assert t.get(path + "/export.docx").status_code == 404


def test_pdf_page_limit():
    pdf = PdfWriter()
    for _ in range(6):
        pdf.add_blank_page(width=200, height=200)
    out = io.BytesIO()
    pdf.write(out)
    with pytest.raises(ValueError, match="Page limit"):
        list(extract(out.getvalue(), "pdf", limit=5))


def test_mixed_ocr():
    font = Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf")
    if (
        not font.exists()
        or not features.check("raqm")
        or not shutil.which("tesseract")
        or "hin"
        not in subprocess.check_output(["tesseract", "--list-langs"], text=True).split()
    ):
        pytest.skip("Requires Hindi Tesseract, shaping and Noto fonts")
    image = Image.new("RGB", (1500, 260), "white")
    draw = ImageDraw.Draw(image)
    draw.text(
        (25, 5),
        "पुस्तकालय सदस्यता प्रमाण पत्र",
        font=ImageFont.truetype(str(font), 68),
        fill="black",
    )
    draw.text(
        (25, 135),
        "Library membership",
        font=ImageFont.truetype("DejaVuSans.ttf", 64),
        fill="black",
    )
    buf = io.BytesIO()
    image.save(buf, "PNG")
    text, scan = next(extract(buf.getvalue(), "png", "hin+eng"))
    assert scan and "सदस्यता" in text and "Library" in text


def test_timing_is_ephemeral(tmp_path):
    with TestClient(
        create_app(Settings(_env_file=None, database=tmp_path / "timing.db"))
    ) as t:
        t.post("/api/auth/guest", json={})
        path = "/api/cases/" + t.post("/api/cases", json={}).json()["id"]
        result = t.post(
            path + "/turn", json={"text": "library card", "revision": 0}
        ).json()
        stats = result["metrics"]
        assert (
            stats["turn_ms"] >= stats["workflow_ms"] >= 0 and stats["retrieval_ms"] >= 0
        )
        assert "gemini_tokens" not in stats and "metrics" not in t.get(path).json()
