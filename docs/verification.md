# Verification report · 2026-12-29

**Evidence level** — development tests and synthetic scripts on Linux. No independent recordings, approved journey, provider billing records or human evaluation were supplied. No live model calls were made during these tests.

## Reproduce

Use the setup in the [README](../README.md). Run these commands at the repository root with Python 3.12 in an isolated environment and no production settings. Use a disposable database for browser tests.

```bash
python -m pytest -q
npm --prefix frontend ci
npm --prefix frontend run build
python -m eval.evaluate
python -m eval.validate
python -m pip install playwright==1.62.0
python -m playwright install chromium
```

With a running local server at http://127.0.0.1:8000 and the production UI bundle, run `python tests/browser_reference.py` using the default service. Stop it, set SERVICE=fixture on the server, restart and run `python tests/browser.py`. Use LIVE_AI=false, guest access, local HTTP cookies and a blank pack pin. The optional CHROMIUM environment variable selects a browser executable. The fixture script saves local screenshots in var/screens. The pilot script creates a throwaway account. Remove the disposable test database afterwards.

## Observed results

- The unchanged baseline passed 24 tests. The upgraded suite passed 44 tests with no skips. Tests cover sessions, expired data, owner isolation, competing edits, legacy rows, socket validation, consent revocation, guarded plans, citation checks, text PDFs, OCR on a generated English image and scanned PDF, exports and speech metric arithmetic.
- A clean npm install, TypeScript check and Vite production build passed with Node 24. The default pilot loaded without horizontal overflow at widths 360, 390, 768 and 1440 CSS pixels. Browser scenarios exercised mobile and desktop layouts, partial drafts, sign-in and resume, markup rendered as text, permission failure, a simulated microphone, real AudioWorklet buffers, interrupted playback and edited transcripts. Recognition and cloud transport were simulated. No physical device, screen reader or native Hindi OCR quality assessment was performed.
- The browser emitted the correct Markdown download filename. The authenticated HTTP response contained the expected missing item and source data. Headless Chromium 138 and 158 canceled native disk saving in this environment. A standalone data-URL text download also canceled. Verify the final saved file on a desktop browser before rollout.
- Dependency resolution succeeded for Python 3.12 on Windows x86-64. Windows execution and the Docker image build were not exercised here.

## Text evaluation

[Baseline results](../eval/results.json) come from the existing [14 Nila scripts](../eval/cases.json). The local implementation passed 14/14 scripted outcomes, including 7/7 completion paths. Historical scoring weights are metadata. There is no composite field-readiness score.

[Public-source pilot results](../eval/validation.json) come from [12 separate scripted cases](../eval/holdout.json), written before running the pilot evaluation. These author-written scenarios are now visible regression data. They do not form an independent validation sample. The runner issues 37 turn requests against a temporary SQLite database using FastAPI TestClient. It compares decisions, reference keys, exact excerpt text, file hashes, retained values and final missing lists.

| Check | Result | Meaning |
| --- | --- | --- |
| Initial intent | 11/12 | First decision matches script |
| Later decisions | 25/25 | Includes direct answers and clarifications |
| Follow-up and retained context | 3/3 each | Expected first reference and unchanged previous values |
| Target citation at selected turn | 6/7 | Explicit follow-up index, otherwise last scripted turn |
| Target citation anywhere in conversation | 7/7 | Additional diagnostic after reviewing the miss |
| Quoted text and digest | 64/64 | Repeated references count separately |
| Completed with correct missing items | 7/7 | Confirmed review and exact missing keys |
| Abstentions | 4/4 | Expected refusal, unknown or outside result without a case decision |
| Injected model timeout | 1/1 | Local fallback selected the expected pathway |

The h12 paraphrase “public lending centre” failed to start the library journey. In h2 the expected address excerpt appears when address proof is discussed. The selected final turn references photos. The strict metric retains that miss. The additional conversation metric measures coverage separately. Neither text matching nor a refusal label establishes claim entailment or freedom from hallucination. Have independent reviewers annotate each claim against the full original text and record unsupported claims per factual claim.

Local turn latency in that run was 25.91 ms p50 and 80.26 ms p95, nearest rank, measured around the TestClient turn call. It excludes microphone capture, provider time, real network, rendering and playback. The two evaluators time different operations. Reruns overwrite the JSON outputs and timings will vary.

## Independent speech and cost protocol

Collect permissioned, anonymized Hindi, Hinglish and English utterances across regions, devices and noise conditions. Keep speakers disjoint across development and final evaluation. Freeze prompts, service versions, models and thresholds before opening the final set. Have a second reviewer check references and code-switch spelling conventions. Include out-of-scope requests, partial corrections, background speech, overlap, interrupted audio and outages. Record failed attempts as well as successes.

For the original development prompts, `python -m eval.evaluate --live-wav var/audio` sends matching case-ID WAV files to Gemini when configured. Use only authorized mono PCM16 recordings of at most 30 seconds. This opt-in command can incur charges and reports first-turn exact matches, latency and uncertainty.

For independent runs save one JSON object per attempted journey in private var/observations.jsonl. Supply language (hi, hi-en or en), condition (quiet or noise), anonymized accent_group, reference and transcript strings for the opening turn, latency_ms from end of speech to final draft, completed boolean and optional billed_usd for the whole attempt from actual provider records. An empty transcript represents recognition failure. Never enter a guessed price.

Run `python -m eval.speech var/observations.jsonl`. The scorer normalizes Unicode NFC, case and punctuation, then sums word edit distance over reference word counts. It reports language and noise slices, accent-group coverage, median latency and billed cost divided by successful completions, including spend on failed attempts. Missing billing data or zero completions leave the per-completion figure null. Review small groups for disclosure risks. Live WER, provider cost, voice quality, time to first audio and production latency remain unmeasured.
