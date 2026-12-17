# Open Shorts Studio

**Make short videos. Find highlights in long footage. Keep your media on your own computer.**

[English](README.md) · [Türkçe](README_TR.md) · [**Download Windows v0.9.0**](https://github.com/mert193-1/open-shorts-studio/releases/download/v0.9.0/Open_Shorts_Studio_Windows_v0.9.0.zip) · [Release notes](https://github.com/mert193-1/open-shorts-studio/releases/tag/v0.9.0) · [Contribute](CONTRIBUTING.md) · [Roadmap](ROADMAP.md)

[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE) [![Version](https://img.shields.io/badge/version-0.9.0--beta-d5a76b)](CHANGELOG.md) [![Release verification](https://github.com/mert193-1/open-shorts-studio/actions/workflows/release_verify.yml/badge.svg)](https://github.com/mert193-1/open-shorts-studio/actions/workflows/release_verify.yml)

Open Shorts Studio is a free, local-first toolkit for independent creators, educators and editors. Turn a script into a vertical video, or find reviewable short-form candidates in an existing long recording. No mandatory cloud account, subscription, or paid API.

![Actual Open Shorts Studio v0.9.0 workspace, with an empty canvas and no bundled content](studio-preview.png)

## Two ways to work

| Start a new Short | Repurpose a long video |
| --- | --- |
| Script → editable scenes → narration → styled captions → vertical MP4 | Import video → ranked candidate moments → preview and adjust → batch MP4/SRT |
| Local voice library, custom media, cover and publishing text | Optional transcript cues, framing, relative activity graph, and reviewable suggestions |

Both workflows include editable captions, a local project library, measured output review and a portable project archive.

![Actual Clip Finder after analyzing a generated 90-second test video, showing timestamp ranges, signal scores and review controls](clip-results.png)

*Real application capture using generated signal-test footage (not a sample project or a prediction of audience engagement).*

## Get started in minutes

- **Windows:** [Get the tested v0.9.0 installer ZIP](https://github.com/mert193-1/open-shorts-studio/releases/download/v0.9.0/Open_Shorts_Studio_Windows_v0.9.0.zip), extract it, then run `Install_Open_Shorts_Studio.cmd`.
- **macOS and Linux:** install Python 3.10+ and full FFmpeg/FFprobe, then run `sh setup_unix.sh` and `sh start_unix.sh` from the source tree.
- Source developers: clone this repository, see [Contributing](CONTRIBUTING.md), then run the app and its tests.
- [SHA-256 for the exact Windows distribution](https://github.com/mert193-1/open-shorts-studio/releases/download/v0.9.0/Open_Shorts_Studio_Windows_v0.9.0.sha256) · [Release notes and source ZIP](https://github.com/mert193-1/open-shorts-studio/releases/tag/v0.9.0) · [Security](SECURITY.md)

**Status:** v0.9.0 public beta. Core rendering and automated platform verification are complete; the shipped Windows ZIP itself was installed and tested on a GitHub-hosted Windows runner. It is not a signed native EXE/MSI. Hardware-specific behavior, the Windows dependency prompts, and optional-model compatibility on all systems still need community testing. Highlight scores are editorial signals, not predictions of views or virality.

## Join the first public beta

We welcome creators and developers alike. A successful test report is just as helpful as a bug report, and you do not need to write code to contribute.

- [Try the Windows installer on your own computer](https://github.com/mert193-1/open-shorts-studio/issues/1)
- [Help improve keyboard navigation and accessibility](https://github.com/mert193-1/open-shorts-studio/issues/2)
- [Improve English/Turkish localization](https://github.com/mert193-1/open-shorts-studio/issues/3)
- [Evaluate highlight rankings with reproducible, rights-cleared media](https://github.com/mert193-1/open-shorts-studio/issues/4)

See the [contribution guide](CONTRIBUTING.md) and [roadmap](ROADMAP.md). If Open Shorts Studio saves you time, a GitHub star helps others discover it.

## Detailed features

Start with an empty project. No example channel, sample scripts, topic-specific pictures, stock footage, logos or music are bundled. The default canvas is a plain colour. You control what goes into every scene.


- **Interface:** English and Turkish selection; core controls and static help are localized. Some dynamically generated technical messages remain in English.
- **Speech model library:** explicit local model downloads, installation status, and selections shared across both editors. Highlight guidance differentiates promising activity from manual review.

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

This is a free, local-first application. There is no mandatory account, recurring fee, upload-to-cloud processing or paid API. Optional models and third-party tools have separate licenses. This version is a distribution candidate, not a hosted multi-user service.

### Windows — per-user installer

1. Download and extract the versioned Windows installer ZIP into a folder. Do not run it from inside the ZIP viewer.
2. Double-click **Install_Open_Shorts_Studio.cmd**. Review its prompts before continuing. The bootstrap checks for Python 3.10+ and a full FFmpeg/FFprobe build and offers free WinGet dependencies if they are missing.
3. Choose whether to install the optional local Piper, Whisper and OpenCV engine packages. Model weights are not included; the user installs compatible models separately.
4. The installer checks all payload hashes, copies a fresh version into `%LOCALAPPDATA%/OpenShortsStudio/versions/`, and creates an isolated Python environment. A real captioned MP4 must pass the setup diagnostic before the stable launcher changes.
5. Launch **Open Shorts Studio** from the Start Menu or `%LOCALAPPDATA%/OpenShortsStudio/Launch_Studio.cmd`. Keep the terminal running while using the application in your browser. No subscription or paid API is required.

Updates preserve the installed data directory (`%LOCALAPPDATA%/OpenShortsStudio/data`) and retain prior version folders; close the running Studio before upgrading. If you initially skipped optional AI engines, run `Setup_AI_Engines.cmd` in the installed folder after closing Studio, then restart. For a previously unpacked portable version, manually copy its full data directory into the installed data folder **before first launch**, or import a portable project ZIP. Do not overwrite existing installed projects. A failed upgrade does not replace the previous launcher. To remove the application, close Studio and run `Uninstall_Studio.cmd` in its installed folder; it retains the data folder and does not remove system dependencies.

This package is an unsigned ZIP/command-script installer, not a signed MSI or native EXE. The integrity manifest detects inconsistent payload bytes, not publisher identity. First setup requires internet for missing dependencies. The optional engines and model weights are fetched only when selected. Installer staging/rollback has automated unit coverage and the exact shipped ZIP passed installation and a real render diagnostic on a Windows CI runner. Interactive WinGet prompts and Start Menu launching on physical user machines still need feedback. Source users may still run `setup_windows.bat` for a portable installation.

### macOS / Linux

Install Python 3.10+ and a full FFmpeg/FFprobe build, then run `sh setup_unix.sh` once and `sh start_unix.sh` to launch. Alternatively:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

### First launch and support

On first launch, click the media engine status in the header to run the System readiness check. The check performs a tiny H.264/AAC export with burned subtitles, checks storage and reports optional packages separately. On the command line, use `python app.py --check`. Copy the report to a support request only after reviewing it. It does not contain uploaded video names or private workspace paths. Optional checks validate engine imports, audio decoding and the OpenCV cascade; they do not establish that any particular model works.

The server is intentionally local-only; browser cross-site requests and external hostnames are rejected. Incoming media is inspected with a limited demuxer list, and queue and free-space guardrails reduce accidental resource exhaustion. Do not deploy this server on the Internet.

## Optional local engines

Inside the virtual environment:

```bash
python -m pip install -r requirements-ai.txt
```

Or install each individually: `piper-tts` (version 1.9+), `faster-whisper`, and `opencv-python-headless`. Restart Studio after installing engines.

- **Piper:** acquire licensed voice files from the [Piper catalog](https://huggingface.co/rhasspy/piper-voices). Place each matching `.onnx` and `.onnx.json` pair in `data/voices/`. The Voice Studio Refresh button discovers them. Multi-speaker variants appear separately with the Python engine. See the [Piper API documentation](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/API_PYTHON.md). Voice weights are not included. In Voice Studio, choose a listed model, follow its model-card link, and confirm its license before clicking Download. Downloads use the upstream Piper CLI with internet access; no media or scripts are sent. After download, inference is local. Or import a ZIP containing only matching model/config pairs (maximum eight models, 350 MB uncompressed); existing model files are never overwritten. ZIP validation checks structure, not the safety or validity of ONNX inference—use trusted sources and review model licensing for commercial use.
- **Whisper:** open My Library → Speech model library, review the model card/license and install tiny, base or small (about 79, 148 or 487 MB). The application verifies the expected revision, file sizes and local model loading before making it available in both editors. Existing local CTranslate2 model directories remain supported. No model is downloaded without consent. See [faster-whisper documentation](https://github.com/SYSTRAN/faster-whisper).
- **OpenCV:** when installed, the face option becomes selectable in Clip Finder. Verify cropping, especially with several faces, distant, occluded or non-frontal faces. The sampled detector may lose or switch subjects.
- **Ollama:** install and run Ollama separately, enter an installed model name. Drafting connects only to the local endpoint 127.0.0.1:11434. Review generated claims.

v0.9.0 verification includes actual synthesis of all six curated Piper voices (five English and one Turkish), real multilingual Whisper tiny download and inference (including long-video highlight ranking), and real OpenCV face detection and tracked export. Speech recognition can mishear words; scores are editing signals, not viral predictions. Actual inference tests use disposable fixtures; the models themselves are not bundled. Base/small models are offered but not individually inference-tested in this release.

## Data & media

The service binds only 127.0.0.1 and rejects non-local Host / post origins. Files and jobs are stored locally under `data/` (or SHORTS_STUDIO_DATA). Stop the app before cleaning this folder. Do not expose this development server directly to the public internet. Use maintained media tools and trusted media. Render jobs are serialized. Analysis streams audio and sampled video activity rather than buffering the whole decoded source in memory; long videos still require sufficient storage and processing time. Named projects retain creator and per-clip caption drafts. Clean masters consume additional disk space, so preserve them for caption revisions. Saved projects reference media and job outputs in the local data directory. Portable ZIPs copy editable inputs only. Back up the whole data directory to preserve all media, edits and completed output. Clearing an asset from the project does not delete its underlying file.

The app does not generate topic-specific imagery, guarantee viral engagement, run a hosted service, or publish to your account. See [ASSETS.md](ASSETS.md), [SECURITY.md](SECURITY.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Core code is MIT licensed; third-party tools and model weights have their own licenses.

## Tests

```bash
python -m unittest discover -s tests -p "test_*.py" -v
python -m unittest discover -s tests -p "integration.py" -v
python -m unittest discover -s tests -p "release_qa.py" -v
```

The integration suite exercises actual FFmpeg outputs, long-video analysis and thumbnails, 540×960 previews, 1080×1920 batch exports with captions and manifest, project reopening and conflict protection, real FFmpeg cancellation, duration-preserving transitions, corrected captions in batch exports, caption-only revisions with audio packet hash equality, safe structural voice-pack import, all five Flite voice previews, dynamic crops with controlled detector points, neutral/custom timeline scenes, animated captions, audio mixes, publishing text and plain/frame covers. Actual decoded output quality measurements, byte-identical delivery ZIP and portable project media round-trip are also verified. Browser UI smoke test (optional, requires Playwright and a local Chromium installation):

```bash
npm install --no-save playwright
npx playwright install chromium
node tests/ui_smoke.cjs
```

The [release-verification workflow](https://github.com/mert193-1/open-shorts-studio/actions/workflows/release_verify.yml) runs core diagnostics and unit tests on Windows, macOS and Linux; Linux additionally runs full media integration, release QA and Chromium smoke tests. The v0.9.0 release passed these platform checks, including verification and installation of the exact distributed Windows ZIP. The optional AI inference checks were performed separately on Linux; this is not exhaustive desktop hardware or model compatibility testing.

### Real-model acceptance (optional)

See `tests/real_ai_qa.py` for repeatable tests with separately acquired licensed model fixtures. The test footage and temporary models are not part of either distribution ZIP.
