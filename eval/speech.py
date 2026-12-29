"""Score consented independent recordings from private JSONL without emitting transcripts."""

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import median
from typing import Literal
from unicodedata import normalize, category
from pydantic import BaseModel, Field, ConfigDict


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


def score(records):
    buckets = defaultdict(list)
    for r in records:
        ref = words(r.reference)
        if not ref:
            raise ValueError("Empty reference")
        pair = (len(ref), distance(ref, words(r.transcript)), r)
        for bucket in ("all", r.language, r.language + "/" + r.condition):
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
                score(
                    Observation.model_validate_json(line) for line in f if line.strip()
                ),
                indent=2,
            )
        )
