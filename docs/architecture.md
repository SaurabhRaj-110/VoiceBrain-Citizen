# VoiceBrain Citizen architecture

~~~mermaid
flowchart TD
 A[Microphone] --> B{Recognition}
 B -->|Browser interim| C[Editable draft]
 B -->|WebSocket PCM| D[Gemini WAV transcription]
 D --> C
 T[Typed answer] --> C
 C -->|HTTP| E[Scope and uncertainty guards]
 E --> F[Structured proposal or local parser]
 F --> G[Workflow and case review]
 H[Reviewed manifest and PDF or text] --> I[Checked section index]
 I --> G
 G <-->|Revision check| J[(SQLite)]
 G --> K[Question and evidence]
 K --> L[Browser voice or ElevenLabs PCM]
 G --> M[Markdown summary or referral]
~~~

## Control and evidence

A single local service uses one pack. At startup it maps reviewed rule keys to extracted source spans. Queries use bounded Unicode phrase matches and optional conjunctions. Structured decisions use rule keys directly. The pack is small enough that a linear scan avoids an external search service. Documents are indexed by role and controlling condition. No web corpus, external tools or arbitrary answer generation are involved.

The first request resolves intent and pathway in one turn. The event records the pathway decision. The current step shows the next unresolved task. Fact collection precedes dependent documents. Natural-language findings remain proposals until the user answers directly or selects a button. Uncertainty prompts clarification. A conditional document stays locked while its controlling answer is unknown. Changing that answer clears obsolete status. Any change invalidates the prior final case. Missing documents permit a referral. Missing required answers block the review endpoint. The final action is a reviewed remedy or the reviewed referral.

A model receives only this turn, topic definitions, current values and pending confirmations. It can classify a question, choose reviewed phrasing, propose grounded spans and order existing summary fields. The server checks spans, keys and route matches, assembles approved text, and rejects incomplete outlines. Gemini never submits anything, composes official requirements or assigns eligibility. If reasoning fails the local parser takes over. Matching remains limited and human review is essential.

## Persistence and speech

The cases table contains id, pack digest, integer revision, JSON state and update time. Each event records the normalized user action, step, decision, proposed changes, reply, evidence keys and engine. This audit history is mutable with the record and does not retain raw speech. A compare-and-swap update prevents stale writes. SQLite runs short synchronous queries. Use one trusted local instance.

Browser recognition can return interim words. The optional cloud path transports mono signed PCM16 blocks over a WebSocket. It wraps the utterance as WAV for one transcription after capture. Audio stays in process memory. A low-confidence result requires a new attempt. Browser speech synthesis is the default. ElevenLabs streams 24 kHz signed PCM16 into scheduled Web Audio buffers. The browser carries odd trailing bytes across frames. Tapping the mic during playback invalidates old callbacks and cancels speech. Provider failures leave visible text available. Browser recognition and live provider calls may transmit user data outside the device.
