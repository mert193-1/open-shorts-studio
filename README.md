# Open Shorts Studio

**Local-first vertical video creation and highlight discovery, for any creator and any topic.**

Start with an empty project. No example channel, sample scripts, topic-specific pictures, stock footage, logos or music are bundled. The default canvas is a plain colour. You control what goes into every scene.

## Features

- **Create Short:** write your own title and script, import your own images/footage if desired, choose a neutral background, voice, captions and export 720×1280 or 1080×1920 H.264 MP4 plus SRT.
- **Scene timeline:** reorder up to 10 scenes, assign media individually, adjust video in-points and fit/fill, set explicit silent-scene durations and narration pauses. Clean cuts and short dips to black or white preserve the scene/audio timeline. Spoken scene length follows narration; this is a shot-list editor, not a multitrack NLE.
- **Voice Studio:** preview five classic Flite profiles where supported; eSpeak and Windows speech when installed; optional Piper neural voices and individual speakers in compatible multi-speaker models. Search by voice, language, or engine; audition and pin a real sample for A/B comparison. Install selected English/Turkish neural models via the upstream Piper catalog or import your own trusted voice-pack ZIP; classic voices are explicitly labeled synthetic.
- **Clip Finder:** import up to 2 GB / 2 hours, rank suggested highlights using audio/visual activity and optional transcript continuity, opening cues, complete boundaries, keyword matching and duplicate suppression, dependent-opening cues and long transcript-gap checks. Review real video thumbnails, a relative activity overview, and source-range playback. Preview the result at 540×960 before full-quality export; queue up to 12 clips (up to 10 minutes total) correct captions relative to each chosen range, and download separate MP4/SRT files and a manifest in one ZIP. Scores are relative ranking estimates, not predicted views.
- **Face framing (optional):** local OpenCV frontal-face detector with sampled, smoothed moving crop. If no face is detected the crop defaults to centre. Experimental mouth-motion framing compares normalized lower-face movement with upper-face movement and prioritizes continuity; it is not speaker diarization or reliable identification. Review every crop.
- **Caption finishing:** editorial, impact, minimal, and animated word highlight. Imported SRT and script timing are estimated at the word level; an installed local faster-whisper model can produce speech-recognized word timestamps. Select caption position and scale. After rendering, edit cue wording and timestamps or direct SRT, seek to cues, review readability advisories, and re-export without rebuilding narration or scenes. Caption-only revisions preserve the original finished audio stream and use a clean master; existing v0.4 renders must be regenerated once for this workflow. Always review text and alignment.
- **Publishing kit:** editable titles derived from your title/script, description and #Shorts, portrait typography cover on a plain canvas or a frame of your own render. No automatic upload or promises of SEO performance.
- **Local workspace:** save named projects and reopen scene edits, asset references, voice/music settings, analysis, selected ranges, export queue and completed outputs. After the first manual save, edits are automatically saved; revision conflicts protect against older tabs overwriting newer edits. Includes optional Ollama drafting, imported sound, background music ducking and mastering.
- **Job controls:** cancel queued or running jobs, including FFmpeg processes. Local model operations may take until the next safe checkpoint to stop.

- **Output review:** audit a completed export (including individual batch clips) using FFprobe, decoded audio loudness/true peak, quiet and near-black interval detection, and sidecar caption timing/reading speed. Download the unchanged MP4, optional SRT and measured JSON report as a delivery ZIP. A warning is an editorial prompt, not an error or platform rule; manual playback and rights review remain necessary.
- **Portable projects:** in My Library, export saved editable inputs as a ZIP with original source media and SHA-256 integrity metadata (up to 4 GiB total media). Import validates archive paths, limits, checksums and media before creating a new independent project. Imported IDs are fresh; the original project is not overwritten. It does not include derived renders, analysis, clip queues/drafts, caption revisions, neural models or machine-local model paths. Preserve the whole local data directory for a full backup; do not share private source media unknowingly.

## Install

### Windows

1. Extract the project into a writable folder.
2. Double-click **setup_windows.bat** and confirm installation. It checks Python and FFmpeg, offers WinGet installation for missing requirements, creates a local virtual environment, installs dependencies, and optionally installs speech/face engines.
3. Use **start_windows.bat** for subsequent launches. Keep the terminal open. Studio runs at http://127.0.0.1:8765.
4. If WinGet is not available, install [Python 3.10+](https://www.python.org/downloads/) and [FFmpeg](https://ffmpeg.org/download.html) manually, including FFprobe and PATH entries; rerun setup.

The setup script is not a packaged Windows executable. It needs internet on its first dependency install. Windows has not yet been tested end-to-end in this development environment.

### macOS / Linux

Install Python 3.10+ and FFmpeg/FFprobe with libx264, AAC and libass, then:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

### Optional local engines

Inside the virtual environment:

```bash
python -m pip install -r requirements-ai.txt
```

Or install each individually: `piper-tts` (version 1.9+), `faster-whisper`, and `opencv-python-headless`. Restart Studio after installing engines.

- **Piper:** acquire licensed voice files from the [Piper catalog](https://huggingface.co/rhasspy/piper-voices). Place each matching `.onnx` and `.onnx.json` pair in `data/voices/`. The Voice Studio Refresh button discovers them. Multi-speaker variants appear separately with the Python engine. See the [Piper API documentation](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/API_PYTHON.md). Voice weights are not included. In Voice Studio, choose a listed model, follow its model-card link, and confirm its license before clicking Download. Downloads use the upstream Piper CLI with internet access; no media or scripts are sent. After download, inference is local. Or import a ZIP containing only matching model/config pairs (maximum eight models, 350 MB uncompressed); existing model files are never overwritten. ZIP validation checks structure, not the safety or validity of ONNX inference—use trusted sources and review model licensing for commercial use.
- **Whisper:** acquire an existing local CTranslate2 compatible model directory and choose it under speech-aligned captions or Clip Finder. No automatic model download. See [faster-whisper documentation](https://github.com/SYSTRAN/faster-whisper).
- **OpenCV:** when installed, the face option becomes selectable in Clip Finder. Verify cropping, especially with several faces, distant, occluded or non-frontal faces. The sampled detector may lose or switch subjects.
- **Ollama:** install and run Ollama separately, enter an installed model name. Drafting connects only to the local endpoint 127.0.0.1:11434. Review generated claims.

Optional engine adapters have unit coverage; curated download invocation was tested with controlled files, not a real network download. Actual Piper neural synthesis, Whisper inference and OpenCV inference were not verified here because packages and weights were unavailable. The moving crop encoding itself was verified using controlled tracking points.

## Data & media

The service binds only 127.0.0.1 and rejects non-local Host / post origins. Files and jobs are stored locally under `data/` (or SHORTS_STUDIO_DATA). Stop the app before cleaning this folder. Do not expose this development server directly to the public internet. Use maintained media tools and trusted media. Render jobs are serialized. Analysis streams audio and sampled video activity rather than buffering the whole decoded source in memory; long videos still require sufficient storage and processing time. Named projects retain creator and per-clip caption drafts. Clean masters consume additional disk space, so preserve them for caption revisions. Saved projects reference media and job outputs in the local data directory. Portable ZIPs copy editable inputs only. Back up the whole data directory to preserve all media, edits and completed output. Clearing an asset from the project does not delete its underlying file.

The app does not generate topic-specific imagery, guarantee viral engagement, run a hosted service, or publish to your account. See [ASSETS.md](ASSETS.md), [SECURITY.md](SECURITY.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Core code is MIT licensed; third-party tools and model weights have their own licenses.

## Tests

```bash
python -m unittest discover -s tests -p "test_*.py" -v
python -m unittest discover -s tests -p "integration.py" -v
```

The integration suite exercises actual FFmpeg outputs, long-video analysis and thumbnails, 540×960 previews, 1080×1920 batch exports with captions and manifest, project reopening and conflict protection, real FFmpeg cancellation, duration-preserving transitions, corrected captions in batch exports, caption-only revisions with audio packet hash equality, safe structural voice-pack import, all five Flite voice previews, dynamic crops with controlled detector points, neutral/custom timeline scenes, animated captions, audio mixes, publishing text and plain/frame covers. Actual decoded output quality measurements, byte-identical delivery ZIP and portable project media round-trip are also verified. Browser UI smoke test (optional, requires Playwright and a local Chromium installation):

```bash
npm install --no-save playwright
npx playwright install chromium
node tests/ui_smoke.cjs
```

The full browser UI test is included but was not run successfully in the development environment because Chromium's executable was unavailable.
