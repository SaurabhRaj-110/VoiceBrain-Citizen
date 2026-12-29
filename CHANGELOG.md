# Changelog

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
