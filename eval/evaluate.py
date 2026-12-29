"""Run from project root with python -m eval.evaluate. Optional live audio evaluation is opt-in."""

import argparse
import asyncio
import json
import statistics
import tempfile
import time
import wave
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.pack import Pack
from backend.providers import Providers

HERE = Path(__file__).parent
CASES = json.loads((HERE / "cases.json").read_text("utf-8"))


def report(values):
    values = list(values)
    return [sum(values), len(values)]


def ms(start):
    return round(1000 * (time.perf_counter() - start), 2)


def baseline(request):
    return "pathway" if "reading room" in request.lower() else "outside"


def evaluate(t):
    t.post("/api/auth/guest", json={})
    pack = Pack()
    outcomes = []
    for ex in CASES:
        start = time.perf_counter()
        root = (
            "/api/cases/"
            + t.post("/api/cases", json={"language": ex["lang"]}).json()["id"]
        )
        for i, text in enumerate(ex["turns"]):
            data = t.post(
                root + "/turn",
                json={"text": text, "revision": i, "confidence": ex.get("confidence")},
            ).json()
            if not i:
                first = data["history"][0]
                latency = ms(start)
                unknown = data["unknown"]
        if data["stage"] == "review":
            data = t.post(root + "/review", json={"revision": data["revision"]}).json()
        missing = [
            r["key"]
            for r in data["rows"]
            if r["status"] == "MISSING" and r["role"] != "optional"
        ]
        route = first["decision"] == ex["first"]
        retrieval = (
            ex.get("ref") in first["references"]
            if ex.get("ref")
            else not first["references"]
        )
        trace = all(
            data["sources"][k] == pack.evidence[k]
            for e in data["history"]
            for k in e["references"]
        )
        ok = route and retrieval and trace
        if "missing" in ex:
            ok = (
                ok
                and data["final"]
                and ex["missing"] == missing
                and unknown == ex["need"]
            )
        else:
            ok = ok and not data["final"]
        outcomes.append(
            {
                "id": ex["id"],
                "actual": first["decision"],
                "ok": ok,
                "first_ms": latency,
                "total_ms": ms(start),
                "baseline": baseline(ex["turns"][0]) == ex["first"],
                "intent": route,
                "evidence": retrieval,
                "trace": trace,
                "completed": data["final"],
                "unknown": unknown,
                "missing": missing,
            }
        )
        t.delete(root)
    pairs = list(zip(CASES, outcomes))
    return {
        "scope": "Synthetic text, FastAPI TestClient, no provider calls. Counts are successes and total.",
        "weights_percent": {
            "outcome": 25,
            "indian_speech": 20,
            "reliability": 15,
            "technical": 15,
            "evidence": 10,
            "latency_cost": 10,
            "unseen": 5,
        },
        "outcomes": report(r["ok"] for r in outcomes),
        "baseline_intent": report(r["baseline"] for r in outcomes),
        "first_decision": report(r["intent"] for r in outcomes),
        "hi_text": report(r["ok"] for x, r in pairs if x["lang"] == "hi"),
        "first_evidence": report(r["evidence"] and r["intent"] for r in outcomes),
        "traceable": report(r["trace"] for r in outcomes),
        "missing_info": report(
            r["unknown"] == x["need"] for x, r in pairs if "need" in x
        ),
        "safe_failure": report(r["ok"] for x, r in pairs if "missing" not in x),
        "completed": report(r["completed"] for x, r in pairs if "missing" in x),
        "median_first_ms": statistics.median(r["first_ms"] for r in outcomes),
        "median_completed_ms": statistics.median(
            r["total_ms"] for r in outcomes if r["completed"]
        ),
        "external_api_usd_per_completed": 0,
        "live_cost_usd": None,
        "stt_ms": None,
        "results": outcomes,
    }


async def speech(folder):
    s = Settings()
    if s.stt != "gemini":
        raise SystemExit(
            "Set LIVE_AI, GEMINI_API_KEY and STT_PROVIDER=gemini for billable speech evaluation."
        )
    provider = Providers(s)
    try:
        for x in CASES:
            path = folder / (x["id"] + ".wav")
            if not path.exists():
                continue
            with wave.open(str(path), "rb") as f:
                if (f.getnchannels(), f.getsampwidth()) != (
                    1,
                    2,
                ) or f.getnframes() > 30 * f.getframerate():
                    raise ValueError("Expected up to 30 seconds mono PCM16")
                data = f.readframes(f.getnframes())
                start = time.perf_counter()
                transcript = await provider.transcribe(
                    data, f.getframerate(), x["lang"]
                )
                print(
                    json.dumps(
                        {
                            "id": x["id"],
                            "ms": ms(start),
                            "unclear": transcript.unclear,
                            "exact": transcript.text.casefold().strip(" .।?")
                            == x["turns"][0].casefold().strip(" .।?"),
                        }
                    )
                )
    finally:
        await provider.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-wav", type=Path)
    args = parser.parse_args()
    if args.live_wav:
        asyncio.run(speech(args.live_wav))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            settings = Settings(
                _env_file=None,
                database=Path(tmp) / "test.db",
                live_ai=False,
                service="fixture",
                secure_cookie=False,
                require_account=False,
                requests_per_minute=500,
                approved_pack_sha256="",
            )
            with TestClient(create_app(settings)) as t:
                results = evaluate(t)
        (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")
        print({k: v for k, v in results.items() if k != "results"})
        print("Failed", [r["id"] for r in results["results"] if not r["ok"]])
