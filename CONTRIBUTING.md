# Contribute to Open Shorts Studio

Thank you for helping make local video creation accessible. All experience levels are welcome, including first-time open-source contributors and people who do not write code.

## Start here

1. Browse the [open issues](https://github.com/mert193-1/open-shorts-studio/issues) and [roadmap](ROADMAP.md). For large changes, discuss the approach in an issue first.
2. Fork the repository and create a branch for one focused change.
3. Install Python 3.10+, full FFmpeg/FFprobe, and the core dependency in a virtual environment:

```sh
python -m venv .venv
# Activate .venv for your operating system.
python -m pip install -r requirements.txt
python app.py --check
python app.py
```

4. Test before opening a pull request:

```sh
python -m unittest discover -s tests -p "test_*.py" -v
python -m unittest discover -s tests -p "integration.py" -v
python -m unittest discover -s tests -p "release_qa.py" -v
```

The optional browser smoke test uses Playwright; see the README. New external ML model weights are **not** needed for core development.

## Useful first contributions

- Test the exact Windows package on your computer and provide a sanitized readiness report.
- Improve keyboard navigation, focus visibility, accessible names or screen reader announcements.
- Translate UI strings or documentation, keeping technical meanings and layout intact.
- Add reproducible, generated test cases for highlight boundaries, captions or framing.
- Improve reporting of FFmpeg/voice-model failures with a specific recovery step.

## Pull requests

Explain the problem, user benefit, reproduction steps, tests run and any limitations. Include an actual screenshot for a visible change if possible. Keep features independent of a specific channel, genre or commercial service.

Prefer local-first, auditable algorithms. Distinguish heuristic rankings from demonstrated results. Do not commit private videos, personal files, tokens or model weights. Use generated/rights-cleared media for fixtures. For security vulnerabilities follow [SECURITY.md](SECURITY.md).

Contributions to source and documentation are made under the project's [MIT license](LICENSE); identify any third-party material and its separate license before including it.
