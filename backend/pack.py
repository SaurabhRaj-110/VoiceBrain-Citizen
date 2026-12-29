"""Load a reviewed claim-to-section map. No answer may cite unverified text."""

import hashlib
import re
import sys
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field
from pypdf import PdfReader

from .config import ROOT
from .models import Model

Word = Annotated[str, Field(min_length=1)]
Pair = tuple[Word, Word]


class Document(Model):
    id: Word
    file: Word
    title: Word
    version: Word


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
    kind: Literal["fixture", "approved"]
    example: Pair
    documents: list[Document]
    rules: list[Rule]


def clean(s):
    return " ".join(s.split())


def sections(path: Path):
    if path.suffix.lower() == ".pdf":
        pages = [page.extract_text() or "" for page in PdfReader(path).pages]
    elif path.suffix.lower() == ".txt":
        pages = path.read_text("utf-8").split("\f")
    else:
        raise ValueError("Expected PDF or UTF-8 TXT")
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
    def __init__(self, folder: Path = ROOT / "data/test_fixtures"):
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
        for d in docs.values():
            path = (folder / d.file).resolve()
            if path.parent != folder.resolve():
                raise ValueError("Source outside pack")
            fingerprint.update(hashlib.sha256(path.read_bytes()).digest())
            pages[d.id] = dict(sections(path))
        self.digest = fingerprint.hexdigest()
        self.evidence = {}
        self.fields = {}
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
                self.evidence[key].append(
                    {
                        "source": doc,
                        "title": d.title,
                        "version": d.version,
                        "page": page,
                        "section": heading,
                        "text": quote,
                        "rule": key,
                    }
                )

    def retrieve(self, text):
        return [
            r
            for r in self.rules.values()
            if matches(text, r.aliases + r.negative)
            or (r.all_terms and all(matches(text, group) for group in r.all_terms))
        ]


def load_pack(pin: str):
    if not pin:
        return Pack()
    pack = Pack(ROOT / "data/approved_pack")
    if pack.demo or pack.digest != pin:
        raise ValueError("Expected reviewed approved pack with matching fingerprint")
    return pack


if __name__ == "__main__":
    pack = Pack(Path(sys.argv[1]))
    print(
        pack.meta.id,
        pack.meta.kind,
        len(pack.evidence),
        "verified rule mappings",
        pack.digest,
    )
