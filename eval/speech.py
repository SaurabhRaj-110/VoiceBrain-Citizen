"""Score consented independent recordings from private JSONL without emitting transcripts."""

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import median
from typing import Literal
from unicodedata import category, normalize

from pydantic import BaseModel, ConfigDict, Field


class Observation(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, hide_input_in_errors=True
    )
    language: Literal["hi", "hi-en", "en"]
    condition: Literal["quiet", "noise"]
    accent_group: str = Field(min_length=1, max_length=50)
    reference: str
    transcript: str
    latency_ms: float = Field(ge=0)
    billed_usd: float | None = Field(None, ge=0)
    completed: bool
    speaker: str | None = Field(None, pattern=r"^[a-z0-9_-]{3,40}$")
    split: Literal["development", "final"] = "development"
    consent: bool = False
    speed: Literal["slow", "normal", "fast"] = "normal"
    phenomena: set[
        Literal[
            "correction",
            "ambiguous",
            "numbers",
            "dates",
            "names",
            "places",
            "documents",
            "switch",
        ]
    ] = set()
    expected_intent: str | None = None
    predicted_intent: str | None = None
    expected_entities: dict[str, str] | None = None
    predicted_entities: dict[str, str] | None = None
    switch_preserved: bool | None = None
    expected_unclear: bool | None = None
    detected_unclear: bool | None = None
    clarified: bool | None = None


def words(text):
    return "".join(
        " " if category(c).startswith("P") else c
        for c in normalize("NFC", text.casefold())
    ).split()


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, w in enumerate(a, 1):
        previous, row = row, [i]
        for j, v in enumerate(b, 1):
            row.append(min(previous[j] + 1, row[-1] + 1, previous[j - 1] + int(w != v)))
    return row[-1]


def evaluate(records):
    records = list(records)
    speakers = {}
    for row in records:
        if not row.consent or not row.speaker:
            raise ValueError("Permission and anonymous speaker code required")
        if speakers.setdefault(row.speaker, row.split) != row.split:
            raise ValueError("Speaker leakage between splits")
    if not records:
        raise ValueError("Empty dataset")
    return {
        split: score(r for r in records if r.split == split)
        for split in sorted(set(speakers.values()))
    }


def ratio(values):
    observed = [v for v in values if v is not None]
    return {
        "n": len(observed),
        "rate": sum(observed) / len(observed) if observed else None,
    }


def score(records):
    buckets = defaultdict(list)
    for r in records:
        ref = words(r.reference)
        if not ref:
            raise ValueError("Empty reference")
        hyp = words(r.transcript)
        pair = (
            len(ref),
            distance(ref, hyp),
            r,
            len("".join(ref)),
            distance("".join(ref), "".join(hyp)),
        )
        for bucket in (
            "all",
            r.language,
            r.language + "/" + r.condition,
            "speed/" + r.speed,
            "accent/" + r.accent_group,
            "length/" + ("short" if len(ref) <= 6 else "long"),
            *["phenomenon/" + x for x in sorted(r.phenomena)],
        ):
            buckets[bucket].append(pair)
    if not buckets:
        raise ValueError("No observations")
    results = {}
    for key, values in buckets.items():
        rows = [v[2] for v in values]
        complete = sum(r.completed for r in rows)
        cost = (
            sum(r.billed_usd for r in rows)
            if all(r.billed_usd is not None for r in rows)
            else None
        )
        results[key] = dict(
            n=len(rows),
            completed=complete,
            accent_groups=len({r.accent_group for r in rows}),
            wer=sum(x[1] for x in values) / sum(x[0] for x in values),
            cer=sum(x[4] for x in values) / sum(x[3] for x in values),
            intent=ratio(
                r.expected_intent == r.predicted_intent
                for r in rows
                if r.expected_intent is not None
            ),
            entities_exact=ratio(
                r.expected_entities == r.predicted_entities
                for r in rows
                if r.expected_entities is not None
            ),
            code_switch=ratio(
                r.switch_preserved for r in rows if "switch" in r.phenomena
            ),
            unclear_accuracy=ratio(
                r.expected_unclear == r.detected_unclear
                for r in rows
                if r.expected_unclear is not None
            ),
            clarification=ratio(r.clarified for r in rows),
            completion=ratio(r.completed for r in rows),
            median_ms=median(r.latency_ms for r in rows),
            billed_usd=cost,
            usd_per_completion=cost / complete
            if cost is not None and complete
            else None,
        )
    return results


if __name__ == "__main__":
    import json

    parser = argparse.ArgumentParser()
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    with args.observations.open(encoding="utf-8") as f:
        print(
            json.dumps(
                evaluate(
                    Observation.model_validate_json(line) for line in f if line.strip()
                ),
                indent=2,
            )
        )
