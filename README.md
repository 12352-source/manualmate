# ManualMate

Enter a car's Year/Make/Model/Trim or VIN, load its owner's manual PDF(s), read them in the app, and ask an
AI agent how to do things or what a warning light / error code means. Answers cite manual pages
(`[M1 p.214]`); clicking a citation opens that page. Prototype: see `PROTOTYPE.md` for what it must prove.

## Prerequisites
- Python 3.12+ (Windows: `py -3`), `git`, and [`just`](https://just.systems) (`winget install Casey.Just` or `brew install just`)
- An Anthropic API key in `ANTHROPIC_API_KEY` for chat answers (the rest works without it)
- Internet access to the free NHTSA vPIC API (VIN / make / model lookups)

## Quick start
```bash
git clone <repo-url> && cd manualmate
just setup      # creates backend/.venv and installs dependencies
just doctor     # tells you exactly what is missing
export ANTHROPIC_API_KEY=...   # PowerShell: $env:ANTHROPIC_API_KEY = "..."
just demo       # then open http://127.0.0.1:8000
```

In the app: enter a vehicle (or VIN) → download your manual PDF from the portal link shown → upload it
(or paste a direct PDF link) → ask questions in the chat.

## Other commands
- `just gate` — format, lint, types, tests, dependency audit, STATUS freshness (fast; keep green)
- `just verify` — end-to-end acceptance against the frozen Q&A set (`baseline/qa.json`; currently not written, so it fails by design)

## Troubleshooting
- **Certificate errors calling NHTSA** (corporate TLS inspection): the app uses the OS trust store via `truststore`; run on the corporate machine/VPN.
- **Chat returns 503**: `ANTHROPIC_API_KEY` is not set in the shell that started the server.
- **"little extractable text"** on a manual: it is a scanned PDF; OCR is out of scope for now.
- The frontend is plain React with vendored libraries (`frontend/vendor/`), no build step and no Node needed.
