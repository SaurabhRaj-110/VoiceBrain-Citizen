"""Local, bounded document extraction. Uploaded data never enters the service index."""

import asyncio
import hashlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Literal

from fastapi import Depends, HTTPException, Request
from pydantic import Field

from .models import Model


class Section(Model):
    heading: str = Field(min_length=1, max_length=180)
    text: str = Field(min_length=1, max_length=30000)


class Structured(Model):
    title: str = Field(min_length=1, max_length=180)
    sections: list[Section] = Field(min_length=1, max_length=100)


def ocr(image, lang):
    buf = io.BytesIO()
    image.convert("RGB").save(buf, "PNG")
    return subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", lang, "--psm", "6"],
        input=buf.getvalue(),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=True,
        timeout=9,
    ).stdout.decode("utf8")


def extract(raw, kind, lang="eng", limit=50):
    if kind == "pdf":
        import pypdfium2 as pdf
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw))
        with pdf.PdfDocument(raw) as doc:
            if not 1 <= len(doc) <= limit:
                raise ValueError("Page limit")
            for i in range(len(doc)):
                page = doc[i]
                text = (
                    reader.pages[i].extract_text()
                    or page.get_textpage().get_text_bounded()
                )
                scan = not text.strip()
                if scan:
                    w, h = page.get_size()
                    scale = min(2.5, 2600 / max(w, h))
                    text = ocr(page.render(scale=scale).to_pil(), lang)
                yield text, scan
    elif kind in ("png", "jpg", "jpeg"):
        from PIL import Image, ImageOps

        im = Image.open(io.BytesIO(raw), formats=["PNG", "JPEG"])
        if im.width * im.height > 12000000:
            raise ValueError("Image too large")
        yield ocr(ImageOps.exif_transpose(im), lang), True
    elif kind == "json":
        doc = Structured.model_validate_json(raw)
        yield "\n".join(f"# {s.heading}\n{s.text}" for s in doc.sections), False
    elif kind == "txt":
        for part in raw.decode("utf-8-sig").split("\f"):
            yield part, False
    else:
        raise ValueError("Unsupported format")


def chunks(text):
    words = text.split()
    for n in range(0, len(words), 100):
        yield " ".join(words[n : n + 120])
        if n + 120 >= len(words):
            break


def install(app, identity, pack, settings, limits):
    slots = asyncio.Semaphore(2)

    @app.post("/api/document")
    async def inspect(
        request: Request,
        purpose: Literal["public", "supporting"] = "public",
        owner=Depends(identity),
    ):
        if not limits.allow(("ocr", owner), 5):
            raise HTTPException(429, "Document limit reached")
        kind = {
            "image/png": "png",
            "image/jpeg": "jpg",
            "application/pdf": "pdf",
            "application/json": "json",
            "text/plain": "txt",
        }.get(request.headers.get("content-type", "").split(";")[0])
        if not kind:
            raise HTTPException(415, "Use PDF, JPEG, PNG, TXT or structured JSON.")
        if slots.locked():
            raise HTTPException(429, "Document reader busy")
        raw = await request.body()
        if not raw:
            raise HTTPException(422, "Empty document")
        async with slots:
            env = {
                k: v
                for k, v in os.environ.items()
                if k.upper()
                in (
                    "PATH",
                    "TMP",
                    "TMPDIR",
                    "TEMP",
                    "SYSTEMROOT",
                    "TESSDATA_PREFIX",
                    "WINDIR",
                    "LANG",
                )
            }
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "backend.documents",
                kind,
                settings.ocr_languages,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=env,
                cwd=Path(__file__).resolve().parents[1],
            )
            try:
                out, _ = await asyncio.wait_for(proc.communicate(raw), 25)
            except TimeoutError:
                raise HTTPException(408, "Document processing timed out")
            finally:
                if proc.returncode is None:
                    proc.kill()
                    await proc.wait()
        if proc.returncode:
            raise HTTPException(
                422, "Unreadable file. Check OCR installation and the five-page limit."
            )
        pages = json.loads(out)
        for page in pages:
            page["topics"] = list(
                dict.fromkeys(
                    r.name[0]
                    for part in chunks(page["preview"])
                    for r in pack.retrieve(part)
                )
            )
        return {
            "pages": pages,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "status": "unverified",
            "purpose": purpose,
        }


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    pages = []
    for i, (text, scan) in enumerate(
        extract(sys.stdin.buffer.read(), *sys.argv[1:], limit=5), 1
    ):
        if i > 5 or not text.strip():
            raise ValueError("Unreadable")
        pages.append(
            dict(
                page=i,
                preview=text.strip()[:1400],
                ocr=scan,
                needs_review=scan or "�" in text,
            )
        )
    print(json.dumps(pages))
