# Changelog

## 3.0.0 · 2026-12-30

- Preserved the 2.0 service structure and recorded a clean 44-test baseline before changes.
- Added opt-in Scribe v2 Realtime with bounded interim drafts, silence termination, manual commit, cancellation after disconnect, clear batch labeling and interruption cleanup. Drafts still require Send.
- Added speaker-disjoint Hindi, Hinglish and Indian English study scoring for WER, CER, intent, entities, code switches, ambiguity and completion. Added numeric timing events, cohort-separated percentiles and invoice-based cost aggregation.
- Bound independent approval to exact localized claim units, conditions and original excerpts. Changed pilot data now requires source rechecking. The organiser service remains disabled.
- Added short corrections, contradiction handling, repeated Hindi and Hinglish explanations and invalidation of obsolete summaries. Expanded Markdown and added Word case files. Separated synthetic supporting examples from unverified public uploads.
- Added password rotation with session revocation, hosted TLS enforcement, call budgets and resource caps. Upgraded Pillow and pypdf after the dependency audit. Added python-docx for the native report.
- Preserved the layout while improving live drafts, keyboard controls, confirmation labels, clarification states, source inspection and OCR warnings.
- Added Linux and Windows verification, isolated browser startup, strict headed DOCX saving and container checks. See [the verification report](docs/verification.md) for observed results and unmeasured outcomes.

## 2.0.0 · 2026-12-29

### Changes for operators

- The default service is now the Prayagraj public-source registration pilot. Select SERVICE=fixture for fictional Nila. No organiser-approved content is shipped. Approved packs require explicit status, review date, HTTPS URL and authority, plus the manifest and content fingerprint.
- A valid session is required for case, speech and upload APIs. Unowned pre-upgrade rows remain quarantined. Case consent defaults to false. See [upgrade steps](docs/security.md).
- The container adds Tesseract English and Hindi resources. Python dependencies add Argon2, Pillow and PDFium. The frontend lockfile drops the unused Fraunces package.

### Application

- Split session handling, case endpoints, dialogue context, document reading, speech and provider interfaces from the existing application. Added health and readiness checks, bounded requests, structured errors and content-minimized logs.
- Added account registration, sign-in, logout, expiring guest sessions, user-specific case history, stale-write protection, consent updates, retention cleanup, deletion, rate limits and WebSocket authorization.
- Added source metadata, excerpt hashes, ranked lexical retrieval, evidence links and private structured document, image and scanned PDF previews. Preserved quotation checks, conditional fields, explicit review, referrals and Markdown export.
- Added contextual Gemini interpretation, confidence handling, follow-up resolution, corrections, language changes and Hinglish response copy in the pilot. The controlled workflow continues to decide permitted transitions.
- Replaced the previous decorative landing illustration with a voice-first responsive UI. Split conversation, composer, case, account, source and document views. Added partial drafts, accessible activity indicators, reduced motion, speech interruption, word highlighting where supported and buffered PCM playback.
- Replaced legacy microphone capture with AudioWorklet and explicit resource cleanup. Added Hindi voice selection and cancellation on socket disconnect.

### Verification

- Kept the original test cases and updated their session and fixture setup. Added pilot and security tests, mock provider failures, OCR, concurrent writes, browser checks and speech scoring tests.
- Retained the 14 synthetic development scripts and added a separate 12-script pilot set, measurements, private recording scoring instructions and a [verification report](docs/verification.md). Archived the prior interface video for historical context.
