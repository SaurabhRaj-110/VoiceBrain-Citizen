import pytest

from eval.speech import Observation, score


def test_wer_and_cost_aggregation():
    first = Observation(
        language="hi",
        condition="quiet",
        accent_group="a",
        reference="हाँ, जी।",
        transcript="हाँ जी",
        latency_ms=120,
        billed_usd=0.01,
        completed=True,
    )
    second = Observation(
        language="hi-en",
        condition="noise",
        accent_group="b",
        reference="library card",
        transcript="Library",
        latency_ms=360,
        billed_usd=0.02,
        completed=False,
    )
    results = score([first, second])
    assert results["hi"]["wer"] == 0 and results["hi-en/noise"]["wer"] == 0.5
    assert results["all"]["wer"] == 0.25 and results["all"]["median_ms"] == 240
    assert results["all"]["usd_per_completion"] == pytest.approx(0.03)
    assert results["hi-en"]["usd_per_completion"] is None
    assert (
        score([first, second.model_copy(update={"billed_usd": None})])["all"][
            "billed_usd"
        ]
        is None
    )
    with pytest.raises(ValueError):
        score([])


def test_independent_speech_splits():
    from eval.speech import evaluate

    row = Observation(
        language="hi-en",
        condition="noise",
        accent_group="g1",
        speaker="spk3",
        reference="मुझे card",
        transcript="मुझे car",
        latency_ms=42,
        completed=False,
        phenomena={"switch", "documents"},
        expected_intent="join",
        predicted_intent="join",
        expected_entities={"document": "card"},
        predicted_entities={},
        switch_preserved=True,
        expected_unclear=True,
        detected_unclear=False,
        clarified=True,
    )
    with pytest.raises(ValueError, match="Permission"):
        evaluate([row])
    row.consent = True
    with pytest.raises(ValueError, match="leakage"):
        evaluate([row, row.model_copy(update={"split": "final"})])
    v = evaluate([row])["development"]["hi-en/noise"]
    assert v["wer"] == 0.5 and v["cer"] == 1 / len("मुझेcard")
    assert (
        v["intent"]["rate"]
        == v["clarification"]["rate"]
        == v["code_switch"]["rate"]
        == 1
    )
    assert (
        v["entities_exact"]["rate"]
        == v["unclear_accuracy"]["rate"]
        == v["completion"]["rate"]
        == 0
    )


def test_cost_and_latency_by_cohort():
    from eval.performance import Journey, aggregate

    rows = [
        Journey(
            cohort=kind,
            completed=ok,
            billed_usd=charge,
            turns=[
                dict(
                    success=ok,
                    metrics=dict(capture_ms=delay, provider_failures=int(not ok)),
                )
            ],
        )
        for kind, ok, charge, delay in (
            ("live", True, 0.25, 300),
            ("live", False, 0.25, 400),
            ("mocked", True, None, 5),
        )
    ]
    report = aggregate(rows)
    assert report["live"]["cost_per_success"] == 0.5
    assert report["live"]["failed_turn_rate"] == 0.5
    assert report["live"]["latency"]["capture_ms"] == {"n": 2, "p50": 300, "p95": 400}
    assert report["mocked"]["billed_usd"] is None
    rows[0].billed_usd = None
    assert aggregate(rows)["live"]["cost_per_success"] is None
