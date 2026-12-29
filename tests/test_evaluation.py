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
