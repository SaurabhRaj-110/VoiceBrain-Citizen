# VoiceBrain Citizen

A voice-first service navigator for EY Techathon 7.0, Challenge I. VoiceBrain turns a spoken need into a source-backed checklist and a mock case file. Users can speak in Hindi, English or a mix, inspect the evidence and correct answers before export.

**Fictional practice journey only.** The selected journey and approved service documents are still required. VoiceBrain helps you understand and prepare for a service journey. It does not make official eligibility decisions or submit applications on your behalf.

## Try the practice scenario

1. Say “Mujhe reading room pass chahiye” and check the transcript.
2. Choose home borrowing and answer “I might have a reader card”. The answer stays unconfirmed.
3. Mark the card missing. Inspect the quoted replacement rule and version.
4. Confirm the loan slip and ask the assistant to submit. It refuses and preserves the checklist.
5. Review the answers and download the referral. Change home borrowing to No to remove the loan slip.

## Implementation

The application uses React, TypeScript, FastAPI and SQLite. The backend checks versioned PDF or text excerpts, applies deterministic requirements and restricts Gemini to structured proposals. Browser speech is the default. Gemini audio transcription and ElevenLabs streaming are optional.

## Source handoff

The initial repository commit contains this overview. The verified application is supplied separately in VoiceBrain-Citizen.zip. Extract it and run the included publish.py with Python 3 and Git authenticated for this private repository. The script checks the source revision and remote contents and pushes the full project without changing connector permissions.

Source revision 901f152bf7cd78a6d3e5e703f81e619cca2342ea contains 40 files including the walkthrough and verification report. The Linux test run passed 23 automated tests. All 14 synthetic text scenarios passed after a phrasing fix. Real-world speech accuracy and live provider latency remain unmeasured.
