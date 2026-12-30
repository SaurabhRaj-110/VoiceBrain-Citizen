# HTTP and WebSocket contract

Use the same origin and keep cookies. Send application/json on POST except raw document uploads. API errors use an error object with status and message. Validation errors omit input. The interactive FastAPI schema is available at /docs.

| Method | Route | Input and result |
| --- | --- | --- |
| GET | /health, /ready | Liveness and database read with loaded service identifier and kind |
| GET | /api/config | Public service metadata, notice, languages through examples, provider choices and policy |
| GET | /api/session | username and guest flags, even when signed out |
| POST | /api/auth/guest | Empty object. Creates a guest session if permitted |
| POST | /api/auth/register, /api/auth/login | username with 3–40 ASCII letters, digits, hyphens or underscores and password of 15–128 characters. Sets vb_session |
| POST | /api/auth/password | current and replacement, 15–128 characters. Change password and revoke all sessions, 204 |
| DELETE | /api/session | Revokes current token and clears cookie, 204 |
| GET | /api/cases | Latest 30 visible cases for this owner and pack |
| POST | /api/cases | Optional language en, hi or hi-en and consent boolean, defaults en and false. Returns 201 with case |
| GET, DELETE | /api/cases/{id} | Read case or permanently remove this owner's case, 204 on deletion |
| POST | /api/cases/{id}/turn | revision, text of 1–500 characters and optional confidence from 0 to 1 |
| POST | /api/cases/{id}/change | revision, field and value yes, no or unsure |
| POST | /api/cases/{id}/preferences | revision, language and consent |
| POST | /api/cases/{id}/review | revision. Finalize a fully answered case |
| GET | /api/cases/{id}/export.docx | Reviewed Office Open XML case file |
| GET | /api/cases/{id}/export | Download text/markdown after review |
| POST | /api/document?purpose=public | Raw PDF, PNG, JPEG, UTF-8 text or JSON document. Optional purpose supporting for synthetic supporting samples. Both return unverified pages, needs_review and OCR flags, previews, topics and SHA-256 |

Turn responses include ephemeral numeric metrics described in [performance](performance.md). Case mutations return a new snapshot including revision, stage, current question key, values, pending, history, rows, unknown, final and sources keyed by rule. Use the returned revision on the next write. Expect 401 on expiry, 404 on hidden or unknown cases, 409 on stale versions or incomplete review, 413 on oversize input, 415 on unsupported types, 422 on invalid fields, 429 on throttling and 503 on storage errors.

Structured document example

```json
{"title":"Reading room notice","sections":[{"heading":"Collection","text":"Sample notice for testing the reader."}]}
```

## /api/speech

Open one WebSocket per action with the session cookie and an allowed Origin. Send a JSON text frame within five seconds containing case (UUID), revision and optionally rate. Messages are bounded to 512 header characters, a 50 second operation and a recommended 128 KiB server frame ceiling.

- With rate from 8000 to 48000, send mono signed PCM16 little-endian binary frames of at most 65536 bytes and at most 30 seconds total. End with an empty binary frame. Gemini returns one JSON object containing text and unclear.
- Without rate the gateway reads the most recent stored assistant reply. ElevenLabs returns binary mono PCM16 at 24000 Hz. Close to interrupt. Arbitrary client text cannot be synthesized.
- Invalid session, revision, consent or action closes with 1008. Bad audio uses 1003, oversize uses 1009 and provider failures use 1011. An origin or connection-limit refusal can occur before upgrade.

Browser-native speech uses no application socket. The editable transcript enters the ordinary turn endpoint only when sent.

### 3.0 streaming extension

STT_PROVIDER=scribe with LIVE_AI=true, a server-side ElevenLabs key and consent uses Scribe v2 Realtime. Send 16 kHz PCM16 with whole samples. Before the zero-length terminator the server can send interim JSON with partial=true and text. Replace the draft on each event. Only the final text and unclear flag finish the turn. Closing cancels the stream. For mixed speech Scribe chooses its own language. Gemini remains batch. Browser recognition depends on the device. The worklet ends a cloud turn after at least three energetic 64 ms frames and 19 quiet frames, or the user can stop manually. This energy heuristic needs field calibration.
