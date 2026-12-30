# Speech study protocol and blank report

**No independent observations have been collected.** Use consented, nonpersonal role-play. Record explicit permission separately for collection, external processing and distribution. Do not distribute recordings by default. Store revocation records separately from randomly generated speaker codes. Store audio and transcripts in access-controlled encrypted storage outside the repository. Use one code across sessions so speakers cannot leak across partitions.

1. Recruit Indian English, Hindi and mixed Hindi-English speakers across regional accent groups and devices. Balance quiet and background noise, speed and short (up to six words) and longer openings. Include self-corrections, ambiguity, numbers, dates, invented names and places, document terminology and code switches. Document device, microphone distance, sample rate and measured noise level in a private study log.
2. Assign whole speakers to development or final before tuning. Lock the model, source digest and thresholds. Independently double-transcribe verbatim, preserving script and hesitations. Resolve disagreements before exposing model output. Have a second person label expected intent, entities and whether a clarification is necessary.
3. Run the entire case through the chosen input path. Keep one JSONL record per attempted journey, including failures. Record the unedited opening transcript, predicted labels, actual clarification and completion after explicit review. Use the same bilingual reviewer rubric for whether the switch survived. Keep all splits in one input so leakage is checked.
4. Use the exact Observation schema from eval/speech.py. Required study fields are consent=true, speaker (anonymous lowercase code), split (development or final), language (hi, hi-en, en), condition (quiet, noise), accent_group (broad code), speed, phenomena, reference, transcript, latency_ms from end of utterance to draft or terminal failure and completed. Labels use expected_intent, predicted_intent, expected_entities and predicted_entities (string maps), expected_unclear, detected_unclear, switch_preserved and clarified. Use billed_usd only when invoices support it.
5. Run `python -m eval.speech var/observations.jsonl` privately. Only normalized copies undergo case folding, NFC and punctuation stripping. WER is pooled word edits per reference word. CER is pooled Unicode code point edits without spaces per reference code point. No transliteration equivalence is assumed. Intent and entity maps require exact equality. Missing predictions with known targets count as errors. Metrics without labels return a null rate and zero denominator. Only switch-tagged examples enter switch preservation. Count human agreement separately.

## Report template

Record the study dates, reviewer independence, consent scope, sampling method, device and noise distribution, model IDs, pack digest, software commit and split counts. Report every metric with its denominator per language and condition. Include confidence intervals grouped by speaker. Suppress identifying small slices.

| Partition / language / condition | Speakers / attempts | WER / CER | Intent / entity exact | Switch / unclear | Clarified / completed | Failure causes |
| --- | --- | --- | --- | --- | --- | --- |
| Independent final | Uncollected | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unknown |

List exclusions, failures, annotation disagreements, measured latency and actual billing coverage. Never combine synthetic, mocked and live cohorts.
