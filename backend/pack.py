"""Load a reviewed claim-to-section map. No answer may cite unverified text."""

import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path
from time import perf_counter
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field

from . import metrics
from .claims import review
from .config import ROOT
from .documents import chunks, extract
from .models import Model

Word = Annotated[str, Field(min_length=1)]
Pair = tuple[Word, Word] | tuple[Word, Word, Word]


class Document(Model):
    id: Word
    file: Word
    title: Word
    version: Word
    authority: Word
    url: Word | None = None
    published: date | None = None
    checked: date | None = None
    status: Literal["synthetic", "source_checked", "approved"]


class Rule(Model):
    key: Word
    role: Literal[
        "pathway",
        "fact",
        "required",
        "conditional",
        "optional",
        "referral",
        "conflict",
        "info",
    ]
    name: Pair
    aliases: list[Word] = Field(min_length=1)
    negative: list[Word] = Field(default_factory=list)
    all_terms: list[list[Word]] = Field(default_factory=list)
    question: Pair | None = None
    when: str | None = None
    explain: Pair
    missing: Pair | None = None
    refs: list[tuple[Word, int, Word, Word]] = Field(min_length=1)


class Manifest(Model):
    id: Word
    kind: Literal["fixture", "reference", "approved"]
    example: Pair
    documents: list[Document]
    rules: list[Rule]


def clean(s):
    return " ".join(s.split())


def sections(path: Path, lang="eng"):
    pages = (
        body for body, _ in extract(path.read_bytes(), path.suffix.lower()[1:], lang)
    )
    for page, body in enumerate(pages, 1):
        if not clean(body):
            raise ValueError(f"Unreadable page {page}. Supply reviewed text or OCR.")
        yield (
            page,
            [
                clean(line).lstrip("# ").strip()
                for line in body.splitlines()
                if clean(line)
            ],
        )


def matches(text, terms):
    return any(
        re.search(
            r"(?<![\w\u0900-\u097f])"
            + re.escape(word.casefold())
            + r"(?![\w\u0900-\u097f])",
            text.casefold(),
        )
        for word in terms
    )


class Pack:
    def __init__(self, folder: Path = ROOT / "data/test_fixtures", lang="eng"):
        raw = (folder / "manifest.json").read_bytes()
        self.meta = Manifest.model_validate_json(raw)
        self.demo = self.meta.kind == "fixture"
        fingerprint = hashlib.sha256(raw)
        self.rules = {r.key: r for r in self.meta.rules}
        docs = {d.id: d for d in self.meta.documents}
        if len(self.rules) != len(self.meta.rules) or len(docs) != len(
            self.meta.documents
        ):
            raise ValueError("Duplicate identifiers")
        (self.pathway,) = [r for r in self.rules.values() if r.role == "pathway"]
        (self.referral,) = [r for r in self.rules.values() if r.role == "referral"]
        pages = {}
        hashes = {}
        expected = {
            "fixture": "synthetic",
            "reference": "source_checked",
            "approved": "approved",
        }[self.meta.kind]
        for d in docs.values():
            if d.status != expected:
                raise ValueError("Verification mismatch")
            if not self.demo:
                url = urlsplit(d.url or "")
                if (
                    url.scheme != "https"
                    or not url.hostname
                    or url.username
                    or not d.checked
                    or re.search(r"[\s<>\[\]()]", d.url)
                ):
                    raise ValueError("Reviewed HTTPS source and check date required")
            path = (folder / d.file).resolve()
            if path.parent != folder.resolve():
                raise ValueError("Source outside pack")
            fingerprint.update(hashlib.sha256(path.read_bytes()).digest())
            hashes[d.id] = hashlib.sha256(path.read_bytes()).hexdigest()
            pages[d.id] = dict(sections(path, lang))
        self.digest = fingerprint.hexdigest()
        self.evidence = {}
        self.fields = {}
        self.index = {}
        for key, r in self.rules.items():
            if not re.fullmatch("[a-z][a-z0-9_]{0,63}", key):
                raise ValueError(key)
            if r.role in ("fact", "required", "conditional", "optional"):
                self.fields[key] = r
                if r.role != "optional" and not r.question:
                    raise ValueError("Missing prompt")
            if (r.role == "conditional") != bool(r.when) or (
                r.when and self.rules[r.when].role != "fact"
            ):
                raise ValueError("Invalid condition")
            if r.role == "conflict" and len(set(r.refs)) < 2:
                raise ValueError("Conflict requires multiple citations")
            self.evidence[key] = []
            for doc, page, heading, quote in r.refs:
                d = docs[doc]
                lines = pages[doc][page]
                if lines.count(heading) != 1:
                    raise ValueError("Missing or ambiguous heading")
                start = lines.index(heading) + 1
                heads = {
                    h
                    for rule in self.rules.values()
                    for did, p, h, _ in rule.refs
                    if (did, p) == (doc, page)
                }
                end = next(
                    (n for n in range(start, len(lines)) if lines[n] in heads),
                    len(lines),
                )
                if clean(quote) not in clean(" ".join(lines[start:end])):
                    raise ValueError("Unverified quotation: " + key)
                self.index.setdefault(key, []).extend(chunks(quote))
                self.evidence[key].append(
                    {
                        "source": doc,
                        "title": d.title,
                        "version": d.version,
                        "page": None if self.meta.kind == "reference" else page,
                        "url": d.url,
                        "authority": d.authority,
                        "status": d.status,
                        "published": d.published.isoformat() if d.published else None,
                        "checked": d.checked.isoformat() if d.checked else None,
                        "sha256": hashes[doc],
                        "section": heading,
                        "text": quote,
                        "rule": key,
                    }
                )

    def retrieve(self, text):
        started = perf_counter()
        terms = set(re.findall(r"[a-z]{4,}", text.casefold())) - {
            "have",
            "about",
            "what",
            "which",
            "this",
            "with",
            "need",
            "your",
            "that",
            "there",
            "where",
            "from",
        }
        ranked = []
        for rule in self.rules.values():
            exact = max(
                (
                    len(w.split())
                    for w in rule.aliases + rule.negative
                    if matches(text, [w])
                ),
                default=0,
            )
            groups = rule.all_terms and all(matches(text, g) for g in rule.all_terms)
            overlap = max(
                (
                    len(terms & set(re.findall(r"[a-z]{4,}", chunk.casefold())))
                    for chunk in self.index[rule.key]
                ),
                default=0,
            )
            if exact or groups or (overlap >= 2 and overlap >= len(terms) * 0.6):
                ranked.append((exact * 4 + overlap + int(bool(groups)), rule))
        metrics.add("retrieval_ms", metrics.elapsed(started))
        return [r for _, r in sorted(ranked, key=lambda pair: -pair[0])]


def load_pack(pin: str, service="fixture", lang="eng"):
    if not pin:
        if service != "prayagraj":
            return Pack()
        pack = Pack(ROOT / "data/prayagraj")
        if (
            pack.meta.kind != "reference"
            or pack.digest
            != "fe8db91191eabf9f764ce9b4daf45fda20563d2f629ad4ae955ad7d2b68c102b"
        ):
            raise ValueError("Pilot wording or evidence changed. Recheck before use.")
        return pack
    pack = Pack(ROOT / "data/approved_pack", lang)
    if pack.meta.kind != "approved" or pack.digest != pin:
        raise ValueError("Expected reviewed approved pack with matching fingerprint")
    annotations = ROOT / "data/approved_pack/reviews.json"
    if (
        not annotations.is_file()
        or review(pack, json.loads(annotations.read_text("utf-8-sig")))["blocked"]
    ):
        raise ValueError("Approved service needs an independent review of every claim")
    return pack


if __name__ == "__main__":
    from .config import Settings

    pack = Pack(Path(sys.argv[1]), Settings().ocr_languages)
    print(
        pack.meta.id,
        pack.meta.kind,
        len(pack.evidence),
        "verified rule mappings",
        pack.digest,
    )
