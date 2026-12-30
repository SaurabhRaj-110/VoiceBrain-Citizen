# Measuring a journey

Use a private, consented study environment. Keep synthetic TestClient requests, simulated browser providers and real sessions in separate files. In the browser, attach this listener before the first turn. Only numeric metrics and a success flag are emitted.

```js
const turns = []
window.addEventListener("voicebrain:turn", event => turns.push(event.detail))
```

After a complete attempt record the captured turns in one private JSONL row with cohort (synthetic, mocked or live), completed (boolean confirmed outcome), turns (the captured array) and optional billed_usd (actual cost of this attempt). Clear the array between attempts. Include failed attempts. The evaluator can also consume synthetic samples containing only measured HTTP metrics. Never fill missing values with zero. Exclude aborted attempts from latency measures that were never reached, and retain their failure counts separately. User cancellations and UI-only controls are not successful speech turns.

Run `python -m eval.performance var/journeys.jsonl`. The tool separates cohorts, reports nearest-rank p50 and p95 and sample counts by metric, failed turns per turn and completed journeys per attempt. Counters are summed where available. Live cost per success includes all billed attempts divided by completed journeys. Missing charges or zero completions leave this null. Reconcile billed amounts with provider records, including separately billed retries. Do not derive bills from a token price or timing.

| Observation | Boundaries and interpretation |
| --- | --- |
| capture_ms, stt_first_ms, stt_final_ms | Capture start to input end, capture start to first returned draft, and input end to final result. Native events vary by platform. Gemini has no interim results. |
| workflow_ms, retrieval_ms, turn_ms | Deterministic response construction, cumulative lexical lookup and server turn handling after case read through save. These intervals overlap. |
| gemini_ms, gemini_tokens, stt_tokens | Structured interpretation round trip, reported total interpretation tokens and reported transcription tokens when supplied by the SDK. Gemini returns complete JSON. There is no token stream or first-token latency. |
| elevenlabs_first_audio_ms, characters | Server log time to first PCM and input character count for an isolated synthesis call. Add to the matching sample only during a controlled single-user run. |
| text_response_ms, tts_first_byte_ms | Browser send to parsed response, and playback request to first PCM chunk. |
| playback_start_ms, send_to_audio_ms, voice_end_to_end_ms | Playback request, submitted turn or capture start to scheduled first PCM playback or native playback event. Includes review time for the full voice interval. Device output delay is unmeasured. |
| provider_failures, application_retries, voice_failures | Interpretation fallback including call-budget rejection, explicit application retries and observed voice failures. No application retry loop is used. SDK-internal retries are unknown. |

Browser timing ends at playback start or text reply. Independently observe full playback, final review and saved export before assigning a completed journey. Compare study conditions and report per-metric coverage. No real provider measurements were available for this release.
