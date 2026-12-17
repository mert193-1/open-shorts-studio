# Changelog

## 0.9.0 — Verified local release candidate
- Turkish/English interface selection and project recovery after language switch.
- Opt-in, pinned-revision multilingual Whisper model library with size checks, staged installation and actual local load verification.
- Highlight guidance distinguishes promising signals and manual review ranges.
- All six curated Piper voice syntheses, Whisper tiny download and transcription, speech highlight ranking, face detection, tracked export and Chromium UI verified.
- Replace two unavailable curated voice entries with verified upstream models; size project import storage checks to actual media.
- Fix faster-whisper/PyAV compatibility; improved engine diagnostics and Windows AI repair helper.
- Native Windows and macOS execution remain unverified.

## 0.8.0 — Windows installation candidate
- Per-user Windows install bootstrap with optional dependency installation, payload manifest, isolated virtual environment and Start Menu shortcut.
- Stable launcher changes only after real media diagnostics pass; failed installs preserve prior versions and user media. Uninstall keeps the workspace.
- Workspace locking prevents multiple Studio servers from writing to the same data directory.
- Automated installer staging, rollback, manifest and concurrency tests. Native Windows execution remains a release gate.

## 0.7.0 — Distribution preparation
- Real local media readiness checks and a UI diagnostic panel, with copyable report.
- Cross-platform setup/start scripts; Windows launch no longer silently installs packages.
- Local-only security headers, origin and fetch-site checks, restricted uploaded-media demuxers, resource guardrails and partial output cleanup.
- Manually triggered multi-platform release verification workflow and expanded browser smoke test. This version is a distribution candidate, not a public hosted service.

## 0.6.0 — Output review and portable editable projects
- Measured output diagnostics: resolution, frame rate, codecs, LUFS, true peak, silence, black intervals and caption timing.
- Review individual full-quality creator, caption-revision and clip exports, including batch clips; previews are excluded.
- Delivery ZIP preserves the original MP4 and SRT and includes a JSON report.
- Portable saved inputs include original media with SHA-256 checksums. Import validates archive paths, sizes and media and creates a new project without overwriting the original. Derived jobs, edit drafts and local model paths are intentionally excluded.
- Regression tests for caption/audio checks, corrupted archives and real HTTP/FFmpeg workflows.

## 0.5.0 — Editorial control and neural voice library
- Explicit opt-in Piper model downloads from a curated six-model English/Turkish catalog; safe ZIP import and real A/B auditions.
- Narration scene pauses; short dips to black/white without timeline overlap or clipped speech.
- Caption cue editor, read-speed advice, placement and size, direct SRT editing, durable drafts and caption-only revisions from clean masters.
- Correct range-relative SRT for individual highlights and persist revisions in batch export queues.
- Transcript-gap and dependent-opening ranking signals; experimental mouth-motion subject framing.
- Expanded media integration coverage (actual transitions and audio packet equality after caption revision), model import validation, and controlled tracking/download tests.

## 0.4.0 — Persistent projects and clip review
- Named local projects, automatic saving after first save, restore and revision conflict protection.
- Streaming audio/visual analysis, bounded memory, improved transcript coverage and cut-boundary ranking.
- Candidate thumbnails, relative activity timeline and selected-range playback.
- 540×960 draft previews, editable batch queue, MP4/SRT outputs and ZIP manifest.
- Cooperative cancellation of queued/running jobs with FFmpeg termination and partial output cleanup.
- Asset clearing controls and retention of per-scene settings during edits.
- Expanded local integration and unit coverage.

## 0.3.0 — General-purpose creator workspace
- Blank, topic-neutral projects; remove sample scripts, default branding and bundled topic art.
- Editable shot timeline with media, in-points, fit/fill and custom silent duration.
- Enhanced transcript ranking with focus terms, boundaries and analysis modes.
- Optional local face detection and smooth moving crop.
- Animated word highlights and optional speech-aligned timings.
- Editable publishing metadata and portrait covers.
- Windows setup, optional local engines and multi-speaker voice discovery.

## 0.2.0 — Editorial Edition
- Add optional illustrated scene packs and eased camera motion (removed in 0.3).
- Add an auditable local voice catalog with five classic Flite voices, optional eSpeak, Windows narration and Piper model discovery.
- Add custom-text voice preview and narration pace control.
- Add three ASS caption styles, optional opening title and brand, estimated character-weighted cue timing.
- Add narration mastering and automatic music ducking for imported music.
- Add host validation and expanded offline workflow tests.

## 0.1.0
- Local script-to-short production, highlight discovery, editable clip export and job history.
