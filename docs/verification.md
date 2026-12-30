# Verification report · Citizen 3.0 · 2026-12-30

**Evidence level** — development tests and synthetic scripts on Linux and Windows. No independent recordings, approved journey, provider billing records or human evaluation were supplied. No live model calls were made during these tests.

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

With port 8000 free, run `python tests/run_browser.py`. The runner starts both services sequentially with temporary databases and custom cloud providers disabled. Set VERIFY_DOWNLOAD=1 on a desktop or run `VERIFY_DOWNLOAD=1 xvfb-run -a python tests/run_browser.py` on Linux with Xvfb to require a saved and readable Word file. CHROMIUM optionally selects an installed executable. Install Tesseract with eng and hin, the Noto Devanagari and DejaVu fonts and a Pillow build with RAQM for the mixed OCR check. Inspect skip reasons with `python -m pytest -q -rs`.

## Release evidence

| Area | Observed outcome |
| --- | --- |
| A · Preserved | Original 44 tests and 14 synthetic Nila outcomes, FastAPI and React architecture, SQLite revisions, Gemini batch, browser speech, ElevenLabs playback, Markdown export |
| B · Implemented | Scribe partials, silence detection, manual stop and interruption, claim gate, correction handling, separate document types, Word export, hosted policy, call limits and timing |
| C · Automation | [First 3.0 run](https://github.com/SaurabhRaj-110/VoiceBrain-Citizen/actions/runs/52695021589) passed on both operating systems. Ubuntu passed 60 tests. Windows passed 57 and skipped three tests requiring OCR or Hindi fonts. Both ran npm ci, TypeScript, Vite, both evaluators and the browser journeys. After adding the disconnect test, [the expanded suite](https://github.com/SaurabhRaj-110/VoiceBrain-Citizen/actions/runs/52695578769) passed 61 tests on Ubuntu and 58 on Windows with the same three skips. The subsequent container probe saw a connection reset at startup. The workflow now waits for application readiness and checks that the container stays running. [Current run history](https://github.com/SaurabhRaj-110/VoiceBrain-Citizen/actions/workflows/verify.yml) records later revisions. |
| D · Mocked providers | Gemini WAV and structured output, timeout fallback, partial Scribe before end-of-turn, final commit, split ElevenLabs frames and browser capture via fake device. No field inference follows from these tests. |
| E · Live providers | No billable tests performed |
| F · Independent speech | Pending consented recordings and held-out speakers. [Protocol and report form](speech.md) |
| G · Independent evidence | Pending approved originals and bilingual review. [Annotation protocol](evidence.md) |
| H · Real latency and cost | Unmeasured. See [instrumentation and billing](performance.md) |
| I · Security | Internal session, owner, revocation, budget, validation and dependency checks. One remaining Pillow advisory. [Security report](security.md) |
| J · Organiser | Official journey, approved versions, reproduction permission, current source verification and independent reviewers outstanding |

The first Linux job built the image and used desktop Chromium in a virtual display to save a DOCX, reopen its ZIP container and find the expected address proof, missing status and library URL in the document XML. Both hosted runners saved the Markdown file. The restricted local environment canceled native disk saves. The hosted desktop result independently verifies that step. Browser checks include 360, 390, 768 and 1440 CSS pixel widths, keyboard activation, session resume, interruption, text fallback and an editable transcript. Accessibility checks with real assistive technology, hardware microphone quality and OCR accuracy on field documents remain outstanding. Generated Hindi and English samples test extraction only.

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

Local turn latency in that run was 18.98 ms p50 and 37.2 ms p95, nearest rank, measured around the TestClient turn call. It excludes microphone capture, provider time, real network, rendering and playback. The two evaluators time different operations. Reruns overwrite the JSON outputs and timings will vary.

## Independent speech and cost protocol

Collect permissioned, anonymized Hindi, Hinglish and English utterances across regions, devices and noise conditions. Keep speakers disjoint across development and final evaluation. Freeze prompts, service versions, models and thresholds before opening the final set. Have a second reviewer check references and code-switch spelling conventions. Include out-of-scope requests, partial corrections, background speech, overlap, interrupted audio and outages. Record failed attempts as well as successes.

For the original development prompts, `python -m eval.evaluate --live-wav var/audio` sends matching case-ID WAV files to Gemini when configured. Use only authorized mono PCM16 recordings of at most 30 seconds. This opt-in command can incur charges and reports first-turn exact matches, latency and uncertainty.

Follow the [speech protocol](speech.md) for consent, speaker codes, annotations and split isolation. The [performance evaluator](performance.md) separately summarizes synthetic, mocked and live timing observations. Word error, code-switch fidelity, live billing and provider latency cannot be inferred from these scripted text outcomes.
