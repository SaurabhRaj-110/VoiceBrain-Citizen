# HTTP and WebSocket contract

FastAPI exposes interactive schemas at /docs. Use JSON. Each case response includes id, revision, language, intent, current field, stage, question, values, pending proposals, unknown keys, history, rows, evidence by rule key, pack fingerprint, final flag and next action. Only share an id with the case owner.

| Method | Path | Input or output |
| --- | --- | --- |
| GET | /api/config | Source mode, provider modes, examples, notice |
| POST | /api/cases | {"language":"en"} or {"language":"hi"} |
| GET | /api/cases/{id} | Current case with inline evidence |
| POST | /api/cases/{id}/turn | {"revision":0,"text":"I need a library pass","confidence":0.94} |
| POST | /api/cases/{id}/change | {"revision":1,"field":"borrow","value":"yes"} |
| POST | /api/cases/{id}/review | Current revision in JSON, e.g. {"revision":3} |
| GET | /api/cases/{id}/export | Markdown attachment for the reviewed revision |
| DELETE | /api/cases/{id} | 204 |

Text is limited to 500 characters, case history to 150 events. Confidence is optional in [0,1]. Below 0.65 requests repetition. Change accepts yes, no or unsure. A new revision is required on each update. 404 means unknown case, 409 indicates a changed case, pack or incomplete review, 422 indicates invalid input or inactive field. Requests from disallowed browser origins cannot mutate data.

## WebSocket /api/speech

Use one connection per utterance. Start with JSON containing case (UUID string) and revision (integer). Add rate (8000 to 96000) for Gemini recognition. Send mono little-endian PCM16 binary frames, then a zero-length frame within 30 seconds of audio. Receive one JSON result with text and unclear. Without rate, ElevenLabs speaks the latest stored answer and returns binary PCM16 frames at 24000 Hz until normal close. Arbitrary synthesis text is rejected. Closing cancels playback. Policy, oversize and provider errors can close with 1008, 1009 or 1011. A speech connection times out after 50 seconds. No speech endpoint is needed for browser voices.
