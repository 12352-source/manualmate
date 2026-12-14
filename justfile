# Single entry point. `just gate` must be green before anything is considered done.
set shell := ["bash", "-cu"]

py := if os() == "windows" { "backend/.venv/Scripts/python" } else { "backend/.venv/bin/python" }

gate: format lint types test deps status guard verified
    @echo "gate: green"

# One-time (and after requirements change): create the venv and install deps.
setup:
    python3 -m venv backend/.venv 2>/dev/null || py -3 -m venv backend/.venv
    {{py}} -m pip install -q -r backend/requirements-dev.txt

format:
    cd backend && ../{{py}} -m ruff format --check . ../scripts

lint:
    cd backend && ../{{py}} -m ruff check . ../scripts

types:
    cd backend && ../{{py}} -m mypy

test:
    cd backend && ../{{py}} -m pytest -q

# Audit declared deps only. Uses the OS trust store so corporate TLS inspection works.
deps:
    cd backend && ../{{py}} -c "import truststore,sys; truststore.inject_into_ssl(); from pip_audit._cli import audit; sys.argv=['pip-audit','-r','requirements.txt']; audit()"

# Freshness as a build property — keep this recipe verbatim.
status:
    #!/usr/bin/env bash
    set -euo pipefail
    status_commit=$(git log -1 --format=%H -- STATUS.md 2>/dev/null || true)
    if [ -z "$status_commit" ]; then
        echo "STALE: STATUS.md has never been committed"; exit 1
    fi
    behind=$(git rev-list --count "$status_commit"..HEAD)
    if [ "$behind" -gt 0 ]; then
        echo "STALE: $behind commit(s) since STATUS.md was last updated"; exit 1
    fi
    echo "status: fresh"

# Baseline immutability — keep this recipe verbatim.
guard:
    #!/usr/bin/env bash
    set -euo pipefail
    [ -d baseline ] || { echo "guard: no baseline/ yet"; exit 0; }
    touched=$(git diff-tree --no-commit-id --name-only -r HEAD 2>/dev/null || true)
    if grep -q '^baseline/' <<<"$touched" && grep -qv -e '^baseline/' -e '^STATUS\.md$' <<<"$touched"; then
        echo "GUARD: HEAD changes baseline/ alongside other files — a baseline update is a decision, land it as its own commit"; exit 1
    fi
    echo "guard: baseline immutable vs HEAD"

# Start the app on loopback and print the literal URL.
demo:
    #!/usr/bin/env bash
    set -euo pipefail
    export NO_PROXY=localhost,127.0.0.1,::1 no_proxy=localhost,127.0.0.1,::1
    echo "ManualMate: open http://127.0.0.1:8000  (Ctrl+C to stop; set ANTHROPIC_API_KEY for chat)"
    cd backend && ../{{py}} -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# E2E acceptance from PROTOTYPE.md (VIN decode, PDF import, cited Q&A on the frozen set).
verify:
    #!/usr/bin/env bash
    set -euo pipefail
    export NO_PROXY=localhost,127.0.0.1,::1 no_proxy=localhost,127.0.0.1,::1
    {{py}} scripts/verify.py
    git rev-parse HEAD > .verify-stamp

# Reports; never fails — keep verbatim.
verified:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ ! -f .verify-stamp ]; then
        echo "verified: NEVER — verify has not run in this checkout"; exit 0
    fi
    stamp="$(cat .verify-stamp)"
    if ! grep -qE '^[0-9a-f]{40}$' <<<"$stamp"; then
        echo "verified: UNKNOWN — .verify-stamp is not a commit sha"; exit 0
    fi
    if [ "$stamp" = "$(git rev-parse HEAD)" ]; then
        echo "verified: at HEAD"; exit 0
    fi
    behind="$(git rev-list --count "$stamp"..HEAD 2>/dev/null || echo '?')"
    echo "verified: STALE — verify last passed $behind commit(s) ago ($(echo "$stamp" | cut -c1-8))"

# Preflight: what a newcomer needs, and the fix for anything missing.
doctor:
    #!/usr/bin/env bash
    miss=0
    ok() { echo "OK   $1"; }
    bad() { echo "MISS $1 — $2"; miss=1; }
    warn() { echo "WARN $1 — $2"; }
    command -v just >/dev/null && ok "just" || bad "just" "winget install Casey.Just  (or brew install just)"
    command -v git >/dev/null && ok "git" || bad "git" "install Git"
    [ -x "{{py}}" ] || [ -x "{{py}}.exe" ] && ok "backend venv" || bad "backend venv" "run: just setup  (needs Python 3.12+)"
    [ -n "${ANTHROPIC_API_KEY:-}" ] && ok "ANTHROPIC_API_KEY" || warn "ANTHROPIC_API_KEY" "not set — the app runs but chat answers return 503"
    [ -f baseline/qa.json ] && ok "baseline/qa.json" || warn "baseline/qa.json" "frozen Q&A set not written yet — verify will fail"
    exit $miss
