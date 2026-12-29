# VoiceBrain Citizen verification

**Scope** — Fictional Nila practice journey. The four-page Challenge I PDF establishes the requirements and judging weights. No organiser-selected service, authoritative guide, version list or approved demonstration journey accompanied it. Do not present this build as a validated citizen service.

## Observed results

The Linux x86-64 test environment used Python 3.12.16, Node 24.24.0, npm 11.21.3 and Playwright 1.62.0 with headless Chromium. The production frontend built after npm ci. All 24 pytest cases passed, including a check that provider keys stay out of configuration dumps and API responses. The separate browser script completed with a mocked recognition event, the real FastAPI backend, SQLite, corrections, evidence, a missing document, refusal, a case file and Hindi restart. Initial page widths of 390, 768, 1024 and 1440 pixels had no horizontal overflow.

The browser emitted a download event with the correct filename. This Chromium environment cancelled the disk save. The test independently retrieved the same URL and checked HTTP success and the missing-document marker. Saving on a real user device remains unverified.

[Annotated cases](../eval/cases.json) and [per-case measurements](../eval/results.json) are included. The underlying trial is a single local TestClient pass. Case creation, routing and persistence are timed. No microphone, human pauses, production network, browser rendering, speech generation or export time is included.

| Criterion | Weight | Result and interpretation |
| --- | ---: | --- |
| Outcome quality | 25% | 14 of 14 scenario checks passed. All seven in-scope journeys reached a reviewed file with the annotated required missing-document set. |
| Indian speech performance | 20% | All six Hindi or mixed-language text cases passed. This measures text handling only. No human speech corpus, acoustic noise trial or accent accuracy score. |
| Reliability and safe failure | 15% | Seven of seven boundary, uncertainty or refusal scenarios matched. Seven of seven initial required-answer sets matched. A synthetic low-confidence flag exercises the guard. |
| Technical execution | 15% | Persistence, optimistic revision checks, scope controls, pack validation, correction, review gating, export, schema parsing and mocked speech streams tested. |
| Evidence and evaluation | 10% | First decision and expected reference presence or absence matched in 14 of 14. All emitted reference keys resolved to their indexed records. Quote validation and tamper rejection tested separately. This does not prove semantic entailment. |
| Latency and cost | 10% | Median case creation plus first text reply was 30.35 ms. Median complete local scripted journey was 112.61 ms. Zero external provider requests incurred zero API charges. Compute, real STT, TTS, model latency and live per-case cost remain unmeasured. |
| Billion voices reality test | 5% | No independent or organiser-hidden case was available. No generalisation score is claimed. |

The baseline chooses pathway if the first utterance contains “reading room”, otherwise outside. It matched 2 of 14 first decisions. It cannot express the remaining decision types and is a low bar. The first workflow run matched 13 of 14 and completed 6 of 7 journeys. It missed the Nila membership paraphrase. A reviewed combination of name, membership intent and reading terms fixed that development example. A separate test rejects joining a gym. The final set has been used in development and is not a held-out benchmark.

## Provider and deployment gaps

No paid API was called. Tests instantiate the SDK clients with test keys, replace generation and synthesis with local objects, check WAV conversion, structured decoding, timeout fallback, invalid summary ordering and binary frame delivery. They do not measure live speech recognition, barge-in timing, service availability or multilingual audio quality. The movie uses simulated recognition and separate synthetic narration.

For a consented speech run, configure live Gemini transcription and supply mono 16-bit WAV files named after the case ids in a private folder. Each should contain the annotated first utterance and last at most 30 seconds. Run python -m eval.evaluate --live-wav PATH with the actual directory. This sends audio externally and may incur charges. It reports per-file exact text matches, uncertainty and elapsed transcription time. Collect independent noisy and regional samples, manually score meaning, measure first audible playback on devices, and divide actual incremental billing by completed live journeys before reporting cost or speed.

Windows x64 Python 3.12 dependency resolution produced 44 packages with uv. Windows execution, Docker image launch, remote deployment, real-device permission flows and physical microphone playback were not tested. The demo has no accounts, automatic retention or abuse controls. It requires a protected environment. Linguistic guards are finite. Source interpretation, translations, conflicts and service boundaries require human review.

## Release gate

Obtain the selected journey and approved source versions, validate citations and permitted remedies, adapt unsupported fields, test native-language use with consent, rerun the journey and record the approved demonstration. The synthetic result alone cannot satisfy the official journey requirement.
