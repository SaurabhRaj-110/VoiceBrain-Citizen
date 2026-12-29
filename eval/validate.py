"""Scripted API evaluation. Synthetic holdout, never an independent citizen sample."""

import json
import tempfile
import hashlib
from pathlib import Path
from math import ceil
from time import perf_counter
from unittest.mock import AsyncMock, patch, PropertyMock
from fastapi.testclient import TestClient
from backend.main import create_app, Settings
from backend.config import ROOT

HERE = Path(__file__).parent


def post(t, url, **payload):
    r = t.post("/api/" + url, json=payload)
    r.raise_for_status()
    return r.json()


def evaluate(t, scenarios):
    post(t, "auth/guest")
    checks = {}
    latencies = []
    observations = {}

    def check(metric, ok):
        counts = checks.setdefault(metric, [0, 0])
        counts[1] += 1
        counts[0] += int(ok)

    for ex in scenarios:
        case = post(t, "cases", language=ex["lang"])
        root = "cases/" + case["id"]
        events = []
        for i, text in enumerate(ex["turns"]):
            start = perf_counter()
            before = case["values"]
            case = post(t, root + "/turn", text=text, revision=case["revision"])
            latencies.append(1000 * (perf_counter() - start))
            e = case["history"][-1]
            events.append(e["decision"])
            ok = e["decision"] == ex["decisions"][i]
            check("first_intent" if i == 0 else "later_decision", ok)
            if i == ex.get("follow"):
                check("followup", ok and e["references"][:1] == [ex["source"]])
                check("context", before == case["values"])
            for key in e["references"]:
                for ref in case["sources"][key]:
                    raw = (
                        ROOT / "data/prayagraj" / (ref["source"] + ".txt")
                    ).read_bytes()
                    check(
                        "citation_integrity",
                        ref["sha256"] == hashlib.sha256(raw).hexdigest()
                        and ref["text"] in raw.decode("utf8"),
                    )
        observations[ex["id"]] = {
            "decisions": events,
            "references": [event["references"] for event in case["history"]],
        }
        if "source" in ex:
            focus = case["history"][ex.get("follow", -1)]
            check(
                "conversation_citation",
                any(ex["source"] in event["references"] for event in case["history"])
                and any(
                    ex["phrase"] in r["text"]
                    for r in case["sources"].get(ex["source"], [])
                ),
            )
            check(
                "relevant_citation",
                ex["source"] in focus["references"]
                and any(
                    ex["phrase"] in r["text"]
                    for r in case["sources"].get(ex["source"], [])
                ),
            )
        if "missing" in ex:
            if case["stage"] == "review":
                case = post(t, root + "/review", revision=case["revision"])
            check(
                "completion_and_missing",
                case["final"]
                and [r["key"] for r in case["rows"] if r["status"] == "MISSING"]
                == ex["missing"],
            )
        if ex["decisions"][0] in {"outside", "absent", "refuse"}:
            check(
                "abstention",
                events == ex["decisions"]
                and not case["intent"]
                and not case["values"]
                and "₹" not in e["reply"],
            )
    return {
        "dataset": "author-written synthetic holdout",
        "checks_passed_total": checks,
        "turns": len(latencies),
        "api_turn_ms": {
            str(p): round(sorted(latencies)[ceil(len(latencies) * p / 100) - 1], 2)
            for p in (50, 95)
        },
        "observed": observations,
    }


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        s = Settings(
            _env_file=None,
            database=Path(tmp) / "eval.db",
            service="prayagraj",
            require_account=False,
            secure_cookie=False,
            live_ai=False,
            approved_pack_sha256="",
            requests_per_minute=500,
        )
        with TestClient(create_app(s)) as t:
            report = evaluate(t, json.loads((HERE / "holdout.json").read_text("utf8")))
        # Inject the failure at the model boundary without creating a live client.
        from backend.providers import Providers

        provider = Providers(s)
        provider.interpret = AsyncMock(side_effect=TimeoutError())
        with (
            TestClient(create_app(s, providers=provider)) as t,
            patch.object(Settings, "ai", new_callable=PropertyMock, return_value=True),
        ):
            post(t, "auth/guest")
            case = post(t, "cases", consent=True)
            e = post(
                t,
                "cases/" + case["id"] + "/turn",
                text="library membership",
                revision=0,
            )["history"][0]
            report["checks_passed_total"]["timeout_recovery"] = [
                int(
                    provider.interpret.await_count == 1
                    and e["engine"] == "fallback"
                    and e["decision"] == "pathway"
                ),
                1,
            ]
    (HERE / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)
