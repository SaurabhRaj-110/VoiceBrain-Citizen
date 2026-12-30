# VoiceBrain Citizen 3.0

Prepare for a public-service visit by speaking or typing in English, Hindi or Hinglish. Start a checklist, ask why a document matters, check source excerpts, correct an answer and download a Word or Markdown case file. The assistant cannot decide eligibility, approve a request or submit an application.

![VoiceBrain Citizen home screen with a microphone, four questions and a text box](docs/citizen.png)

**Pilot scope.** The default journey covers registration at Government Public Library Prayagraj. The pilot uses short excerpts from the library’s [services](https://www.gplp.up.gov.in/services/services), [membership](https://www.gplp.up.gov.in/membership) and [contact](https://www.gplp.up.gov.in/contact) pages. The source check date is 2026-12-29. Publication dates are unknown. Confirm changes and exceptions with the library. This project has no organiser-approved pack, independent field validation or authority to represent the library.

**EY Techathon 7.0 Challenge I** · The demonstration covers one service, necessary questions, confirmation, supported next steps and referral. Official activation is disabled. Obtain the selected journey and versions and follow [source admission](data/approved_pack/README.md) before using a competition pack. [Competition walkthrough](docs/walkthrough.md) · [Results and remaining work](docs/verification.md)

## Local setup

Use Python 3.12 and Node.js 24 with npm. Run commands from the repository root. No GPU or provider key is required for local text and checklist use. Start with nonpersonal test data.

### Linux

```bash
git clone https://github.com/SaurabhRaj-110/VoiceBrain-Citizen.git
cd VoiceBrain-Citizen
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log --ws-max-size 131072
```

### Windows PowerShell

```powershell
git clone https://github.com/SaurabhRaj-110/VoiceBrain-Citizen.git
Set-Location VoiceBrain-Citizen
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log --ws-max-size 131072
```

Open [the app](http://127.0.0.1:8000/). Select **Get a library card**. Answer yes, no, yes, then open **Case file** and confirm. Try the [full walkthrough](docs/walkthrough.md). To develop with hot reload, separately run `npm --prefix frontend run dev` with the backend on port 8000. Keep the same hostname for both services.

For OCR, install Tesseract with English and Hindi language data. On Debian or Ubuntu run `sudo apt-get install tesseract-ocr tesseract-ocr-hin`. On Windows install Tesseract, add its directory to PATH and check `tesseract --list-langs` for eng and hin. Set `OCR_LANGUAGES=eng+hin` before starting the server. Text PDFs, UTF-8 text and structured JSON work without Tesseract.

## Configuration

Use process variables or create a private root `.env`. Restart after changes. Keep keys in a deployment secret store. Git ignores all environment files. Never prefix provider credentials with VITE_.

| Variable | Default | Purpose |
| --- | --- | --- |
| SERVICE | prayagraj | Use fixture only for the fictional Nila journey |
| APPROVED_PACK_SHA256 | empty | A nonempty pin overrides SERVICE and requires a matching approved pack and [independent review](docs/evidence.md) |
| LIVE_AI | false | Enable configured cloud adapters after case consent |
| GEMINI_API_KEY, ELEVENLABS_API_KEY | unset | Server credentials, each optional |
| GEMINI_MODEL | gemini-2.5-flash | Schema-constrained interpretation, ordering and optional audio |
| STT_PROVIDER | browser | browser, scribe for live partials, or gemini for a single final draft |
| TTS_PROVIDER | browser | browser or elevenlabs |
| ELEVENLABS_MODEL | eleven_flash_v2_5 | Streaming PCM model |
| ELEVENLABS_VOICE_ID | JBFqnCBsd6RMkjVDRZzb | Default voice identifier |
| ELEVENLABS_HINDI_VOICE_ID | empty | Voice for Hindi and Hinglish, otherwise default |
| OCR_LANGUAGES | eng | Installed Tesseract languages |
| DATABASE | var/cases.sqlite3 | Private writable SQLite file |
| ORIGINS | localhost and 127.0.0.1 over HTTP on ports 8000 and 5173 | Comma-separated exact origins without trailing slashes |
| HOSTED | false | Require HTTPS, WSS, HTTPS-only origins, registered accounts and secure cookies |
| PROVIDER_CALLS_PER_MINUTE | 60 | Shared application call budget per process, 0 disables custom provider calls |
| REQUIRE_ACCOUNT, SECURE_COOKIE | false, false | Require a registered user and HTTPS cookies in hosted deployments |
| SESSION_HOURS | 12 | Absolute session lifetime, 1–168 |
| RETENTION_DAYS | 7 | Days since last case write, 1–90 |
| REQUESTS_PER_MINUTE | 120 | Per client IP and server process, 1–2000 |

Browser recognition may use an external service even with LIVE_AI off. The first use prompts for case-level consent. When LIVE_AI is enabled and Gemini is configured, consenting also enables interpretation of typed turns. Muting controls playback. **Settings → Disable provider access** revokes consent for future calls. Voice service loss leaves text available.

### Voice choices

For live cloud partials set LIVE_AI=true and STT_PROVIDER=scribe and supply the server-side ELEVENLABS_API_KEY. TTS_PROVIDER=elevenlabs enables streamed speech with the same key. Scribe uses 16 kHz PCM. The optional Gemini path waits for capture to end. Set GEMINI_API_KEY for Gemini interpretation or transcription. Missing keys fall back to the browser. Each case requires consent. Tap the microphone to interrupt, tap again to finish and check the editable draft. Escape stops active audio. Text remains available. These services may incur charges.

## Verification

Use the virtual environment Python for all Python commands, including on Windows.

```bash
python -m pytest -q
python -m eval.evaluate
python -m eval.validate
python -m backend.pack data/prayagraj
npm --prefix frontend run build
```

For isolated browser tests, install playwright==1.62.0 in the test environment, run `python -m playwright install chromium`, then `python tests/run_browser.py` with port 8000 free. Set VERIFY_DOWNLOAD=1 in a desktop session for the strict Word download check. See [CI](.github/workflows/verify.yml), [speech validation](docs/speech.md), [claim review](docs/evidence.md) and [performance measurement](docs/performance.md).

Read [test methodology and limitations](docs/verification.md) before interpreting results. The two evaluators write synthetic results to separate files. The browser suites require Playwright and a running local server.

## Deployment and maintenance

```bash
docker build -t voicebrain-citizen:3 .
docker run --rm -p 127.0.0.1:8000:8000 -v citizen-data:/app/var voicebrain-citizen:3
```

The multistage build serves the React bundle with FastAPI as an unprivileged user and includes English and Hindi OCR. Mount a reviewed pack read-only at /app/data/approved_pack when using a pin. Keep one server process on local storage. For HTTPS staging use a trusted reverse proxy, upgrade WebSocket connections, disable sensitive access logs, limit request bodies, set HOSTED=true, the exact HTTPS ORIGINS, REQUIRE_ACCOUNT=true and SECURE_COOKIE=true. Configure trusted proxy addresses explicitly. Check /health and /ready. Keep pilot access restricted. Review [migration, retention and security](docs/security.md) before using an old database or any real data.

## Troubleshooting

- A missing home page usually means the UI was built after server startup. Build it and restart FastAPI.
- If voice fails, use localhost or HTTPS, check site permissions and installed voices, and try text. Use a supported recognition browser or configure Gemini audio. Gemini returns the transcript after capture stops.
- For a 401, renew your session. A 403 can indicate a mismatched origin or disabled guest mode. For a 409 refresh a stale case, finish pending confirmations or start a new case after a source update.
- For a 422 on a document, check its content type, page count, readable text and OCR language files. Use public notices or synthetic supporting examples only.
- On SQLite lock errors use a single server, check disk permissions and retry after other writes finish. Back up data before migrations.

[Audit](docs/audit.md) · [Architecture](docs/architecture.md) · [API](docs/api.md) · [Source review](data/approved_pack/README.md) · [Changelog](CHANGELOG.md)
