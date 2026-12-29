# VoiceBrain Citizen

VoiceBrain turns a spoken need into a checklist, a cited mock summary or referral, and a next step. It supports English, Hindi and common Hindi-English expressions. FastAPI serves the React application and a versioned SQLite case store. No GPU or API key is needed for the practice journey.

**Fictional demo only.** The EY Techathon 7.0 Challenge I brief describes the work. It does not supply the selected journey or its approved sources. Nila reading room, its desk and every rule in the fixtures are invented for testing. Never rely on them for a real service.

VoiceBrain helps you understand and prepare for a service journey. It does not make official eligibility decisions or submit applications on your behalf.

[Watch the simulated walkthrough](docs/VoiceBrain-Citizen.mp4) · [Try the script](docs/walkthrough.md) · [Read the verification report](docs/verification.md)

## Run locally

Use Python 3.12 and Node 24 with npm. Open a terminal in the extracted project folder. Run one set of commands. No environment file is necessary.

### Linux

~~~bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
(cd frontend && npm ci && npm run build)
.venv/bin/python -m uvicorn backend.main:app --no-access-log --ws-max-size 131072
~~~

### Windows PowerShell

~~~powershell
py -3.12 -m venv .venv
.venvScriptspython.exe -m pip install -r requirements.txt
Push-Location frontend
npm.cmd ci
npm.cmd run build
Pop-Location
.venvScriptspython.exe -m uvicorn backend.main:app --no-access-log --ws-max-size 131072
~~~

Open [localhost on port 8000](http://localhost:8000). Choose a language before starting. Tap the microphone, speak, check the transcript and send. You can type or try the sample if recognition is unavailable. Choose Start over to delete the active case. For development run the API on port 8000 and run npm run dev inside frontend. Rebuild the UI and restart the API for a single-process launch.

## Providers and sources

The demo runs without credentials. For live providers, use server environment variables or create a private `.env` file beside this README. All `.env` variants are intentionally excluded from Git and the Docker build context. Never put credentials in frontend code or Vite variables. Use the following settings as a local starting point. Add credentials only on your own server.

~~~dotenv
LIVE_AI=false
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
STT_PROVIDER=browser
TTS_PROVIDER=browser
ELEVENLABS_API_KEY=
ELEVENLABS_MODEL=eleven_flash_v2_5
APPROVED_PACK_SHA256=
DATABASE=var/cases.sqlite3
~~~

The source pack and the choice of providers are independent.

- With LIVE_AI=false the backend uses local rules. Browser speech recognition and voices depend on the OS and browser and may use network services. Only typed practice is fully local.
- With LIVE_AI=true and GEMINI_API_KEY set, Gemini proposes interpretations and the order of the case summary. Set GEMINI_MODEL to a model your account supports with structured outputs and audio. The application selects reviewed questions and explanations and controls their use.
- STT_PROVIDER=gemini sends microphone PCM on a WebSocket and waits for transcription after recording. The default browser provider can show interim text. TTS_PROVIDER=elevenlabs needs LIVE_AI=true and ELEVENLABS_API_KEY. Configure ELEVENLABS_MODEL and ELEVENLABS_VOICE_ID for a voice enabled for 24 kHz PCM and the selected languages. Missing provider keys fall back to browser speech or local reasoning. Provider calls may be billed. Use only consented test data.
- Leave APPROVED_PACK_SHA256 blank for the demo. See [pack review](data/approved_pack/README.md) before any real use. No credentials, raw organiser sources or case databases belong in Git.
- DATABASE selects a local SQLite file. ORIGINS is a comma-separated list of exact origins including scheme and port. Restart after changing configuration.

## Tests and evaluation

Use the project interpreter from above in place of python if your environment is inactive.

~~~bash
python -m pytest -q
python -m eval.evaluate
~~~

The optional browser test needs a running demo server, a disposable database, and a separate shell.

~~~bash
python -m pip install playwright==1.62.0
python -m playwright install chromium
python tests/browser.py
~~~

The test mocks recognition and mutes playback. It saves screenshots under var/screens, checks the download event and verifies the actual Markdown response. CHROMIUM may name a local executable. See [verification](docs/verification.md) for limitations and optional live audio measurement.

## Deployment and data

~~~bash
docker build -t voicebrain-citizen .
docker run --rm -p 127.0.0.1:8000:8000 -v citizen-state:/app/var voicebrain-citizen
~~~

Add --env-file .env before the image name for secrets. Mount a reviewed pack read-only at /app/data/approved_pack for an approved run. The container uses an unprivileged account. Keep a single instance on a persistent local volume. Deploy behind HTTPS with WebSocket forwarding, an authenticated access gateway, rate and request-size limits, exact origins and redacted proxy logs before any shared testing. This prototype does not implement user accounts or per-user authorization. Case URLs contain a bearer-like identifier and must be kept private. Avoid public deployment.

Stop the process before copying the SQLite file for a backup. Protect the backup like the original. Restore with the same pack and fingerprint. Start over removes the active database record. Closing a tab loses the session identifier and does not delete the record. For disposable runs stop the service and delete the designated database and any sidecars. Retire backups and exported documents separately. There is no automatic retention policy or secure-erasure guarantee.

## Troubleshooting

- If the UI returns 404, build frontend before starting the API. If npm fails, verify the Node version and rerun npm ci from frontend.
- For microphone problems use localhost or HTTPS, permit microphone access, choose a supported voice or use text. Captions can differ across accents. Do not submit an incorrect transcript.
- A 409 requires a reload or a new case after a pack change. If an old tab cannot reload its case, use Start over. A provider timeout preserves text and can fall back to rules. Confirm language and document answers before continuing.
- An invalid pack stops startup. Fix the reviewed document mapping and revalidate. Never disable the fingerprint check to bypass errors.
- If the browser cancels saving Markdown, check its download policy and try another supported browser. The same case can be re-exported until it is changed or deleted.

[Architecture](docs/architecture.md) · [API](docs/api.md) · [Measurements](eval/results.json)
