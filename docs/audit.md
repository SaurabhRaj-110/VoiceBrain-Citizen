# Architecture audit and delivery decisions

Baseline reviewed at af8fb95312f02ec33b5932cbe68ed323e40b7df7. The local source tree matched GitHub. All 24 original pytest cases passed before changes. The audit covered configuration, dependencies, Dockerfile, SQL, routes, providers, workflow, packs, React, browser tests, evaluation and existing documentation.

| Area | Baseline and risk | 2.0 change |
| --- | --- | --- |
| Case storage | SQLite JSON cases included source digest and revision. A UUID was enough to retrieve or delete a case. | Keep atomic revision checks. Add owner filters to every action, session expiry and isolation tests. Quarantine legacy rows. |
| Transport | Case routes and audio lived together. Audio authorisation depended on the case identifier. | Separate sessions, HTTP actions, documents and socket handlers. Require origin, consent, owner and revision for speech. |
| Dialogue | Phrase matching handled simple answers. Pronouns and interruptions could lose context. | Preserve rule validation and conditional invalidation. Track the discussed topic, pending answers and current question. Ask for confirmation of extracted facts. |
| Sources | Quote-to-section checks worked. The only bundled journey was invented and scans lacked OCR. | Retain validation and conflict handling. Add a limited public-source pilot, provenance metadata, local OCR, reference ranking and private pack admission. |
| Providers | Gemini could return typed plans, ElevenLabs could stream audio. Their live quality was unknown. | Keep official SDKs. Add context, confidence, explicit consent, language-aware voices, disconnect handling and injected failures. |
| Product | One large UI handled recording, navigation, checklist and summary. A stale recording or playback could affect a later turn. | Split panels, case view, composer and transport. Use a capture worklet, cancellation tokens and a single active UI mutation. |
| Validation | Fourteen scripted text examples could not establish speech accuracy or public-service safety. | Retain the baseline. Add separate holdout scripts, private audio scoring, browser checks and explicit limitations. |

The implementation order was isolation, evidence and dialogue, audio, UI, then regression testing and documentation. Remaining blockers include independent approval, human review of translated claims, real speech and accessibility testing, and security and load review. See [verification](verification.md) and [security](security.md).

## 3.0 baseline · 2026-12-30

The working tree matched commit 71be05dff7bfad8aa4f0bab369c4484d2ccc5efc. Before edits, pytest passed 44 tests in 12.59 seconds on Linux and the production TypeScript and Vite build passed. The existing socket transported frames but accumulated Gemini input until the end marker. Browser recognition could show interim drafts. Other gaps included self-reported speech outcomes, no independent meaning check, untested desktop saving and no hosted release gate. This release retains the workflow, routes, React layout, SQLite storage and development fixtures.
