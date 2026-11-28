# Lesson Handout Studio / 授業レジュメ工房

[日本語](README.ja.md) · [Privacy and security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

**Getting started: [step-by-step Windows installation guide (Japanese)](docs/INSTALL.ja.md).**

Turn recorded lessons or transcripts into editable, illustrated PowerPoint handouts.
Built from a vocational machining instructor's classroom workflow, with the goal of helping educators and people passing on manufacturing skills.

**Experimental source preview — Windows only, Japanese UI and lesson prompts. Not a universal installer or a hosted service.** English documentation does not mean English lesson generation has been validated.

## Features

- Multiple recordings or transcripts (including SRT) per lesson; local Whisper transcription.
- Lesson organization, diagrams, image checks, and editable PowerPoint output.
- Original transcript retention and source/timestamp references.
- Saved progress, resumable stages, and revision history.
- Upload an existing PPTX, replace selected text, add material, or highlight important phrases.
- Optional trusted-LAN access; public preview defaults to localhost.

## Important dependencies

This version uses an existing **Codex ChatGPT login** and a **Codex Primary Runtime** containing Node, `@oai/artifact-tool`, and Python with `python-pptx`, `lxml`, and Pillow. These components are **not included or relicensed** here. Availability may vary by account, version, and installation. Installing only the Python requirements will NOT make PPTX export work.

The image-generation bridge uses version-dependent CLI flags and generated-image output paths. It is experimental, not a stable public API integration. No API keys are requested; each user supplies their own supported account. Usage limits and service charges depend on that account. No unlimited/free image-generation promise is made.

Whisper and ffmpeg are required for audio input only. Existing transcript uploads do not require running Whisper. Whisper models are downloaded separately by Whisper and consume disk space.

## Setup for technical testers

1. Use Windows 11 with Python 3.11+ (the original development PC used Python 3.14; see the isolated-environment validation below).
2. Ensure the required Codex CLI/login and Primary Runtime are already available through your own installation. If unavailable, this preview cannot export PPTX; do not download runtime binaries from untrusted sources.
3. In this folder, create an isolated environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe doctor.py
```

4. For audio, install/configure Whisper and ffmpeg separately so `whisper` and `ffmpeg` are on PATH. Reuse an existing installation if available.
5. Run `start.cmd`. Upload non-sensitive test transcripts first. Each upload group becomes one lesson.

`start.cmd --lan` explicitly enables access on a private LAN interface. LAN mode has **no application login**: use only a trusted network; never expose port 8517 to the internet.

## Data and output

Data is saved under `app/教材データ` by default; `LESSON_DATA` can select another folder. PPTX filenames include the lesson title. Original files and revision history remain available. Closing a browser does not necessarily stop the worker, but the PC must stay awake; AI stages need network access.

Only speech recognition and file handling are local. Relevant transcript text, lesson content, and images are sent to the configured AI service during generation/review. Do not upload student data or confidential manufacturing material without appropriate authorization.

AI diagrams can have incorrect axes, contact relationships, directions or tooling details. Automated checks do not certify technical correctness. Have a qualified instructor review the output before teaching or using it for machine operation.

## Current limitations and roadmap

- Independent-PC installation and broader Windows compatibility still need testing.
- Replace the bundled-runtime dependency with a documented, independently installable export backend.
- Stabilize the image-generation provider interface and dependency versions.
- Add English UI and multilingual content validation, then additional languages.
- Improve layout checks and technical-illustration review.

## License

Original application code in this repository: [MIT](LICENSE), copyright 2026 tsukuru-nannan. Dependencies and external services retain their own terms. No recordings, real lesson decks, credentials, model weights, proprietary fonts or runtime binaries are included. See [third-party notes](THIRD_PARTY.md).

## Runtime discovery troubleshooting

Windows can deny access to package registration or directory enumeration even when the runtime is installed. Ask your Codex environment to locate its installed workspace dependency runtime. Pass that actual package folder or its `dependencies` directory to:

```powershell
.\.venv\Scripts\python.exe configure_runtime.py "PATH_TO_INSTALLED_RUNTIME"
.\.venv\Scripts\python.exe doctor.py
```

This validates the location and saves `runtime.local.json` (Git-ignored); it does not install or redistribute a runtime. `LESSON_RUNTIME` takes priority if set. Update the local configuration if a Codex update moves the runtime. The doctor tests executable startup, Python imports and login status without making AI calls; image access and a full export still require testing.

## Validation status

A fresh virtual environment on the original Windows PC completed an actual SRT → AI image → 5-slide PPTX test on 2026-11-28. This is not yet a second-PC test. See [validation and reproduction steps](docs/VALIDATION.md).
