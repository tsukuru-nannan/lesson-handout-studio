# Validation — 2026-11-28

## Scope

The public GitHub repository was cloned into a separate working directory. The runtime-discovery fix was applied, and a new Python virtual environment was created without system site packages. Requirements were installed from the published requirements file. The existing Codex login and separately installed Codex Primary Runtime were reused; personal lesson folders were not used.

This is **not** a test on a second physical PC or a Windows installation without Codex. It does not remove the external-runtime dependency.

## Environment

- Windows; Python 3.14.2
- Streamlit 1.67.0; Pillow 12.3.0
- Codex Primary Runtime bundle 26.1123.11515
- Actual Codex text generation, image generation and image review (no mocked AI responses)

## Results

- Runtime detection: explicit package and dependencies paths, local saved configuration, invalid path handling passed unit tests.
- Environment doctor: Node startup, artifact-tool import, bundled Python imports and Codex login passed.
- Streamlit landing page loaded in AppTest without exceptions.
- A synthetic 36-second, three-segment SRT completed the normal receive/build/export pipeline.
- Output: 5 slides, 1 embedded generated image, 5 rendered page previews, 84 editable text XML elements; no omitted-image warnings.
- All five final previews were visually reviewed; no obvious text overflow/overlap was observed.
- No Whisper transcription was performed because input was an SRT, not audio.

The initial automated CLI test needed permission to let Codex write its own session data. This was a testing-environment permission, not a need to copy credentials. All account data remained local.

## Reproduce (uses AI allowance)

After configuring the runtime and passing `doctor.py`, run:

```powershell
.\.venv\Scripts\python.exe tools/smoke_test.py --workdir "C:\Temp\lesson-studio-smoke"
```

The test uses `tests/fixtures/lines.srt`, creates data outside the repository, and can resume with the same workdir. Inspect all output previews. It is deliberately not run in GitHub Actions, which only runs static checks and unit tests.

## Still untested

A second PC, audio/Whisper end-to-end, every PPTX edit mode, other Codex account types and runtime versions, non-Japanese output, and independent installation without Codex Primary Runtime.

## Independent Windows installation test — 2026-11-28

A separate GitHub-hosted `windows-latest` virtual machine checked out the public repository, installed Python 3.12, created a fresh virtual environment and installed `requirements.txt`.

Passed: requirements installation; Streamlit lesson screen; PPTX edit/upload screen; synthetic SRT ingestion; actual loopback HTTP server health check.

[Successful run](https://github.com/tsukuru-nannan/lesson-handout-studio/actions/runs/46130208076)

This verifies a second Windows environment, **not a second physical Windows 11 PC with Codex**. The test deliberately makes no AI calls and contains no credentials. Codex login, image generation, PPTX output, the launcher runtime gate and Whisper audio recognition were not validated on this runner. A full run on another user's Codex-equipped PC remains outstanding. The previously documented full AI/PPTX test was on the original PC in an isolated Python environment.
