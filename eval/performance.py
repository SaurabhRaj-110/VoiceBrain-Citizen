"""Aggregate anonymous, cohort-separated attempt records from local study sessions."""

import argparse
import json
from collections import defaultdict
from math import ceil
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Sample(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, strict=True, hide_input_in_errors=True
    )
    success: bool
    metrics: dict[str, float]

    @model_validator(mode="after")
    def validate_metrics(self):
        valid = {
            "capture_ms",
            "stt_first_ms",
            "stt_final_ms",
            "gemini_ms",
            "workflow_ms",
            "retrieval_ms",
            "turn_ms",
            "text_response_ms",
            "tts_first_byte_ms",
            "playback_start_ms",
            "send_to_audio_ms",
            "voice_end_to_end_ms",
            "elevenlabs_first_audio_ms",
            "provider_failures",
            "application_retries",
            "gemini_tokens",
            "stt_tokens",
            "voice_failures",
            "characters",
        }
        if self.metrics.keys() - valid or any(v < 0 for v in self.metrics.values()):
            raise ValueError("Invalid metrics")
        return self


class Journey(BaseModel):
    model_config = Sample.model_config
    cohort: Literal["synthetic", "mocked", "live"]
    completed: bool
    turns: list[Sample] = Field(min_length=1)
    billed_usd: float | None = Field(None, ge=0)


def aggregate(records):
    groups = defaultdict(list)
    for row in records:
        groups[row.cohort].append(row)
    if not groups:
        raise ValueError("No attempts")
    report = {}
    for cohort, runs in groups.items():
        turns = [turn for r in runs for turn in r.turns]
        totals = defaultdict(float)
        times = defaultdict(list)
        for turn in turns:
            for key, value in turn.metrics.items():
                if key.endswith("_ms"):
                    times[key].append(value)
                else:
                    totals[key] += value
        completed = sum(r.completed for r in runs)
        cost = (
            sum(r.billed_usd for r in runs)
            if cohort == "live" and all(r.billed_usd is not None for r in runs)
            else None
        )
        report[cohort] = dict(
            attempts=len(runs),
            turns=len(turns),
            success_rate=completed / len(runs),
            failed_turn_rate=sum(not t.success for t in turns) / len(turns),
            usage=totals,
            billed_usd=cost,
            cost_per_success=cost / completed
            if completed and cost is not None
            else None,
            latency={
                k: {
                    "n": len(vals),
                    **{
                        f"p{p}": sorted(vals)[ceil(p * len(vals) / 100) - 1]
                        for p in (50, 95)
                    },
                }
                for k, vals in times.items()
            },
        )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("journeys", type=Path)
    with parser.parse_args().journeys.open(encoding="utf-8-sig") as f:
        print(
            json.dumps(
                aggregate(
                    Journey.model_validate_json(line) for line in f if line.strip()
                ),
                indent=2,
            )
        )
