# Open Shorts Studio

**A local-first workspace for vertical video creation and highlight discovery.**
No subscription, upload to a remote service, API key, or cloud render is required for the core workflow.

![Cosmic scene example](web/assets/cosmic.jpg)

## What you can do

- **Create Short:** write a script or load an original example, choose an animated space style, select English local narration or use your own audio, add optional footage/images and export vertical H.264 MP4 (720×1280 or 1080×1920), with optional burned captions and an SRT file.
- **Clip Finder:** import a long video (up to 2 GB / 2 hours), discover 15–60 second highlight candidates, review each time interval and its evidence, change the boundaries, choose center crop, blurred background or full-image fit, then export a 1080×1920 MP4.
- **My Library:** reopen analysis results and download previously completed export files.
- **Optional local AI:** generate editable script drafts with an installed Ollama model; improve clip analysis with an existing faster-whisper model or SRT transcript.

> Scores are heuristics, not a prediction of virality. An energetic soundtrack may score highly even if its content is not suitable. Review every candidate and its context.

## Installation

Requirements: Python 3.10+; FFmpeg and FFprobe on PATH (build with libx264, AAC and libass/subtitles); Pillow (from requirements.txt). For built-in English narration, use an FFmpeg build containing flite or eSpeak NG. Windows System.Speech is a fallback. You can always use silent mode or import a voice track.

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

## Workflow

### Create a Short

1. Enter a title and script (or load an example).
2. Select an original procedural planetary aesthetic; optionally upload up to 10 scene assets and your own narration.
3. Choose resolution and captions; render and watch the output.
4. Download MP4 and SRT; check accuracy, rights, framing and captions before publishing.

Narration duration follows the spoken audio. In silent mode the selected duration is a target. Script-to-caption timing is approximate, not word-aligned. Original motion graphics are procedurally painted and animated with camera movement; this is **not** a generative photorealistic video model.

### Find clips

1. Select the source video. Browser preview support depends on its codec/container, but FFmpeg may support sources your browser cannot play.
2. Select a target duration and number of suggestions; attach a transcript or configure an offline speech model if desired.
3. Analyze. Click a suggested range to seek the preview and inspect reasons.
4. Adjust seconds and framing, export and review. Captions are available only with an imported/generated transcript.

The analysis samples low-resolution video frames and per-second audio RMS, normalizes audio against the video's own baseline, identifies visual changes, and ranks candidate windows. When available, transcript coverage and opening hooks add information. Overlapping suggestions are suppressed. Transcript-aware candidates may adjust boundaries slightly. No speaker tracking or automatic face-centered crop is implemented.

## Data & safety

The HTTP service listens on 127.0.0.1 only; it is not a public web server. Media and job metadata are stored in the local `data/` folder (or set SHORTS_STUDIO_DATA). They survive restarts. Stop the program before deleting unnecessary local media. The uploads directory and all generated videos are ignored by Git. Do not expose this development server to the Internet. Never put API keys, user media or private information in Git.

Opening media involves FFmpeg and Pillow: use maintained versions and only trusted media. Input size is capped; rendering is serialized; two-hour videos can use significant RAM and time. There is no account login, auto-publish, music library or engagement guarantee.

## Tests

```bash
python -m unittest discover -s tests -p "test_*.py" -v
python -m unittest discover -s tests -p "integration.py" -v
```

The real integration test performs upload, SRT-aware ranking, 1080p export, HTTP Range playback, and narrated creator export. The optional model integrations require independently installed models and are not covered by the real integration test.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md). See [SECURITY.md](SECURITY.md) for local security guidance. Initial development focuses on reliable offline tooling and useful creator control; next steps include word-aligned captions, preview proxies, smarter framing, local model evaluation, multilingual UI, editing timeline and packaging.

The code is prepared for MIT release; repository visibility is intentionally private until the maintainer approves public release. FFmpeg, Pillow, optional models, and third-party media have their own licenses. Only publish assets you have rights to distribute.
