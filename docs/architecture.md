# Runtime architecture

FastAPI serves the built React client, a JSON API and a speech socket. One process loads one service pack. Browser speech may use the operating system or a browser vendor. All custom cloud integrations run in Python.

```mermaid
flowchart TD
    UI["React client"] -->|Text and edits| API["Case API"]
    UI -->|PCM or playback request| WS["Speech gateway"]
    UI -->|Public notice| Reader["Isolated preview process"]
    Reader -->|Unverified text| UI
    WS -->|Batch WAV| STT["Gemini transcription"]
    WS -->|PCM frames| Scribe["Scribe realtime"]
    Scribe -->|Interim and committed text| UI
    STT -->|Editable draft| UI
    API --> Guard["Scope and privacy checks"]
    Guard -->|Permitted with consent| AI["Gemini structured plan"]
    AI --> Flow["Workflow validation"]
    Guard -->|Local path| Flow
    Pack["Reviewed rules and source excerpts"] --> Flow
    Flow -->|Compare and save| DB["SQLite"]
    DB -->|Latest authorized reply| WS
    WS --> TTS["ElevenLabs PCM stream"]
    TTS --> UI
    Flow -->|Citations and checklist| UI
```

## Processing a turn

1. The application in backend/main.py loads Settings, Pack, Store and provider adapters. backend/contracts.py defines the provider and persistence interfaces. backend/security.py handles cookies, limits and JSON errors.
2. backend/api.py reads the case under the authenticated owner and submitted revision. backend/workflow.py checks scope, common identifiers, noise and authority requests. A permitted turn may call Providers.interpret with case facts, pending values, language, active question and discussion topic. Gemini supplies a typed plan. Parser errors and timeouts return to local rules.
3. backend/dialogue.py resolves follow-ups from saved events. The workflow checks spans, topic keys and uncertainty. A model confidence below 0.65 triggers clarification. A journey suggested without a lexical match needs a quoted span and at least 0.85 confidence. These thresholds are heuristics. An extracted yes or no remains pending until confirmed. Direct answers and explicit checklist edits can confirm a fact. Unsure leaves it open.
4. A controlling fact precedes dependent fields. A changed answer invalidates a prior final summary. Review requires answers to every active nonoptional question. A confirmed missing document can produce a referral. The optional AI summary step can only reorder existing rows. The server constructs every reply from controlled wording and user answer labels.
5. backend/storage.py updates the JSON snapshot only if owner, pack and revision still match. A concurrent loser gets 409. Database transactions do not span network calls. Only confirmed cases export. Both report formats use workflow.report_lines for matching case data.

## Two document paths

The trusted path uses backend/pack.py. The server checks the shipped pilot digest. For private approved packs backend/claims.py requires review of every language variant before any case starts. It checks headings, verbatim quotations, source status and dependencies before indexing. The digest covers manifest bytes and each file digest in manifest order. The source hashes identify the stored files. For the web pilot those files contain curated excerpts, not whole web pages. Reviewers must verify meaning, translation, completeness and ongoing validity separately.

The lexical index splits quoted text into windows of 120 words with a 100-word step. A rule qualifies through an exact alias, all required term groups, or at least two matching English terms covering 60% of query terms. Ranking weights the longest alias by four, adds the maximum term overlap and one point for a complete term-group match. Hindi and Hinglish rely primarily on aliases and contextual interpretation. This small index has no embedding service. Only pre-mapped rules can contribute claims.

The untrusted path in backend/documents.py accepts a public notice. PDF text extraction precedes page OCR. Images use Tesseract. Text uses form feeds, and JSON uses titled sections. A subprocess returns bounded previews with possible topic matches. Previews cannot create evidence, alter case answers or reach Gemini. [Pack admission](../data/approved_pack/README.md) is a separate operator procedure.

## Speech and UI

frontend/src/main.tsx coordinates session, navigation, revision, consent and state. Conversation.tsx, Panels.tsx and CaseFile.tsx render the separate experiences. api.ts and types.ts define HTTP interaction. speech.ts manages one active capture or playback, clearing media tracks, audio contexts, timers and sockets on cancellation. pcm.js produces 1024-sample blocks and flushes a final partial block. The browser STT path displays interim results. Gemini receives a complete WAV after capture ends. Scribe streams partial drafts until a manual or silence-triggered commit. Every path requires explicit send. Read-along uses browser word events when available. ElevenLabs sends audio without word alignment. Its player carries an odd trailing byte across frames and schedules PCM buffers on a shared playback clock. Microphone activation interrupts playback. There is no continuous background listening.
