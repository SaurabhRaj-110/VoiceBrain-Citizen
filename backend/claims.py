"""Bind independent decisions to the exact pack, localized wording and citations."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Verdict = Literal[
    "SUPPORTED", "PARTIALLY_SUPPORTED", "UNSUPPORTED", "CONFLICTING", "NOT_ESTABLISHED"
]


class Annotation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)
    reviewer: str = Field(min_length=2, max_length=64)
    reviewed: str
    verdict: Verdict
    relevant: list[bool]
    supports: list[bool]
    faithful: bool
    assumptions: bool
    rationale: str = Field(min_length=5)


def claims(pack):
    for key, r in pack.rules.items():
        for field in ("name", "question", "explain", "missing"):
            texts = getattr(r, field)
            if not texts:
                continue
            for i, lang in enumerate(("en", "hi", "hi-en")):
                yield dict(
                    id=f"{key}.{field}.{lang}",
                    pack=pack.digest,
                    requirement=key,
                    role=r.role,
                    condition=r.when,
                    field=field,
                    language=lang,
                    text=texts[i] if i < len(texts) else texts[1],
                    english=texts[0],
                    sources=pack.evidence[key],
                )


def review(pack, rows):
    expected = {x["id"]: x for x in claims(pack)}
    decisions = {}
    relevant = []
    supports = []
    translations = []
    for row in rows:
        claim = row["claim"]
        key = claim["id"]
        if key not in expected or expected.pop(key) != claim:
            raise ValueError("Duplicate or changed claim")
        a = Annotation.model_validate(row["annotation"])
        if (
            not a.reviewer.strip()
            or not a.rationale.strip()
            or date.fromisoformat(a.reviewed) > date.today()
        ):
            raise ValueError("Invalid review attribution")
        if not len(a.supports) == len(a.relevant) == len(claim["sources"]):
            raise ValueError("Annotate every citation")
        relevant.extend(a.relevant)
        supports.extend(x and y for x, y in zip(a.relevant, a.supports))
        if claim["language"] != "en":
            translations.append(a.faithful)
        conflict = claim["role"] == "conflict"
        expected_status = (
            "CONFLICTING" if conflict and claim["field"] == "explain" else "SUPPORTED"
        )
        decisions[key] = (
            a.verdict == expected_status
            and all(a.relevant)
            and all(a.supports)
            and a.faithful
            and not a.assumptions
        )
    if expected:
        raise ValueError("Incomplete claim set")
    return dict(
        claims=len(decisions),
        citation_precision=sum(supports) / len(supports),
        citation_relevance=sum(relevant) / len(relevant),
        translation_fidelity=sum(translations) / len(translations),
        unsupported_claim_rate=sum(not ok for ok in decisions.values())
        / len(decisions),
        blocked=[k for k, v in decisions.items() if not v],
    )
