# Contributing

## Scope

This repository is intentionally small. Keep changes focused, practical, and easy to review.

## Development Setup

```bash
git clone https://github.com/August1314/TStoMP4.git
cd TStoMP4
sh setup_anaconda.sh
```

## Local Verification

Before opening a PR, run:

```bash
/opt/anaconda3/bin/python -m py_compile index.py converter.py
sh -n run.sh setup_anaconda.sh
```

If you change conversion behavior, also verify one real `.ts` to `.mp4` conversion locally.

## Style

- Prefer simple solutions over abstraction-heavy designs
- Keep GUI logic in `index.py`
- Keep conversion and validation logic in `converter.py`
- Avoid adding dependencies unless they directly improve the app
- Keep comments concise and in Chinese when adding new code comments

## Pull Requests

- Use a focused title
- Explain what changed and why
- Include verification steps you ran
- Add screenshots for GUI changes when relevant
