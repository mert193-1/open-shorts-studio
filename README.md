# Open Shorts Studio

**A local-first workspace for vertical video creation and highlight discovery.**
No subscription, upload to a remote service, API key, or cloud render is required for the core workflow.

![Illustration from the Earth Rings documentary pack](web/assets/rings-orbit.jpg)

**v0.2 — Editorial Edition.** Original artwork, scene-aware motion, editable narration and finishing controls.

## What you can do

- **Create Short:** write a script or load an original example, choose original editorial artwork or an animated space style, audition local voices, select a narration pace or import your own audio, add optional footage/images and export vertical H.264 MP4 (720×1280 or 1080×1920), with optional burned captions and an SRT file.
- **Voice Studio:** five selectable English Flite voices where supported, eSpeak Turkish/English when installed, Windows default voice when available, and optional local Piper neural models. Preview a custom sentence before rendering.
- **Finishing:** three caption treatments, optional title/brand, voice mastering, and your own music with automatic ducking.
- **Clip Finder:** import a long video (up to 2 GB / 2 hours), discover 15–60 second highlight candidates, review each time interval and its evidence, change the boundaries, choose center crop, blurred background or full-image fit, then export a 1080×1920 MP4.
- **My Library:** reopen analysis results and download previously completed export files.
- **Optional local AI:** generate editable script drafts with an installed Ollama model; improve clip analysis with an existing faster-whisper model or SRT transcript.

> Scores are heuristics, not a prediction of virality. An energetic soundtrack may score highly even if its content is not suitable. Review every candidate and its context.

## Installation

Requirements: Python 3.10+; FFmpeg and FFprobe on PATH (build with libx264, AAC and libass/subtitles); Pillow (from requirements.txt). For built-in English narration, use an FFmpeg build containing flite or eSpeak NG. Windows System.Speech is an explicitly selected option. Voices depend on the installed engines and are never silently substituted. You can always use silent mode or import a voice track.

### Windows

1. Install Python from [python.org](https://www.python.org/downloads/) and select Add Python to PATH.
2. Install FFmpeg from the [official download page](https://ffmpeg.org/download.html); ensure both ffmpeg.exe and ffprobe.exe are on PATH.
3. Extract the project and double-click **start_windows.bat**. It creates a virtual environment, installs Pillow and starts the app in your browser.
4. Keep the terminal open while using the app. Open http://127.0.0.1:8765 if the browser does not open automatically.

### macOS / Linux

Install Python and FFmpeg using your preferred package manager. Then run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Use `python app.py --no-browser --port 8765` for manual browser launch.

### Optional AI

- **Ollama:** install Ollama from its official distribution, obtain a model that fits your hardware, ensure it is running, then enter that installed model's name under “Draft with local AI.” The application uses the local endpoint 127.0.0.1:11434. It does not download models or send the script to a remote API.
- **Whisper:** inside the virtual environment, install `faster-whisper` if desired. Obtain a compatible CTranslate2 model directory separately and select its path in Clip Finder. Automatic model download is disabled. Alternatively, import an SRT file without installing a model.

### Optional neural narration (Piper)

Classic Flite and eSpeak voices can sound robotic. For a more natural voice, install
Piper in the project virtual environment:

```bash
python -m pip install piper-tts
```

Obtain an appropriate local model from the [Piper voice catalog](https://huggingface.co/rhasspy/piper-voices).
Read the selected model's license before redistributing its files or commercial outputs.
Place the matching `name.onnx` and `name.onnx.json` files in `data/voices/`
(or the `voices/` subfolder of your configured data directory). Refresh Voice Studio.
A compatible `piper` executable can also be configured with `PIPER_EXECUTABLE`.
The application does not fetch model weights, and they are not included in this release.
Model discovery has been tested; neural synthesis requires a separately installed model and runtime and has not been end-to-end verified here.

## Workflow

### Create a Short

1. Enter a title and script (or load an example).
2. Select the Earth Rings editorial scene pack or an original procedural planetary aesthetic; optionally upload up to 10 scene assets.
3. Preview a voice and set pace, or upload a narration track. Select caption style, title, brand and optional licensed background music. Choose resolution, render and watch the output.
4. Download MP4 and SRT; check accuracy, rights, framing and captions before publishing.

Narration duration follows the spoken audio. In silent mode the selected duration is a target. Script-to-caption timing is approximate, not word-aligned. Original procedural graphics and the Earth Rings illustrated stills are animated with eased camera movement; this is **not** a full-motion generative video model or real documentary footage. The illustration pack is designed specifically for the Earth Rings script; use your own assets for unrelated subjects. See [ASSETS.md](ASSETS.md).

### Find clips

1. Select the source video. Browser preview support depends on its codec/container, but FFmpeg may support sources your browser cannot play.
2. Select a target duration and number of suggestions; attach a transcript or configure an offline speech model if desired.
3. Analyze. Click a suggested range to seek the preview and inspect reasons.
4. Adjust seconds and framing, export and review. Captions are available only with an imported/generated transcript.

The analysis samples low-resolution video frames and per-second audio RMS, normalizes audio against the video's own baseline, identifies visual changes, and ranks candidate windows. When available, transcript coverage and opening hooks add information. Overlapping suggestions are suppressed. Transcript-aware candidates may adjust boundaries slightly. No speaker tracking or automatic face-centered crop is implemented.

## Data & safety

The HTTP service listens on 127.0.0.1 only; it is not a public web server. Media and job metadata are stored in the local `data/` folder (or set SHORTS_STUDIO_DATA). They survive restarts. Stop the program before deleting unnecessary local media. The uploads directory and all generated videos are ignored by Git. Do not expose this development server to the Internet. Never put API keys, user media or private information in Git.

Opening media involves FFmpeg and Pillow: use maintained versions and only trusted media. Input size is capped; rendering is serialized; two-hour videos can use significant RAM and time. There is no account login, auto-publish, bundled music library or engagement guarantee. Background audio is user-provided and must be cleared for the intended use.

## Tests

```bash
python -m unittest discover -s tests -p "test_*.py" -v
python -m unittest discover -s tests -p "integration.py" -v
```

The real integration test performs upload, SRT-aware ranking, 1080p export, HTTP Range playback, all five Flite voice previews (when available), narrated creator export, imported music with voice mastering, and rejection of non-local Host headers. The optional model integrations require independently installed models and are not covered by the real integration test.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md). See [SECURITY.md](SECURITY.md) for local security guidance. Initial development focuses on reliable offline tooling and useful creator control; next steps include word-aligned captions, preview proxies, smarter framing, local model evaluation, multilingual UI, editing timeline and packaging.

The code is prepared for MIT release; repository visibility is intentionally private until the maintainer approves public release. FFmpeg, Pillow, optional models, and third-party media have their own licenses. Only publish assets you have rights to distribute.
