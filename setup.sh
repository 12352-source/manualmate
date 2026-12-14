#!/usr/bin/env bash
# One-time setup after cloning: point git at the repo's shared hooks so that
# committing a change to STATUS.md or HANDOFF.md republishes the Rip n Ship hub's pages.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
git config core.hooksPath hooks
chmod +x hooks/* 2>/dev/null || true
echo "hooks installed (core.hooksPath=hooks)."
echo "Publishing needs the rip-n-ship-hub repo as a sibling dir (or \$RIP_N_SHIP_HUB),"
echo "plus CONFLUENCE_URL + CONFLUENCE_PERSONAL_TOKEN in your env, and VPN."
