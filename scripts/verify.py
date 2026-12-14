"""E2E acceptance for ManualMate (see PROTOTYPE.md).

Starts the real app on 127.0.0.1, then checks: VIN decode, PDF import + text extraction, and cited
Q&A against the frozen set in baseline/qa.json. Exits non-zero unless every check passes.
Missing inputs (qa.json, API key, manual PDF) are failures, never skips: unverified is not verified.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent
PORT = 8765
BASE = f"http://127.0.0.1:{PORT}/api"
KNOWN_VIN = ("1HGCM82633A004352", 2003, "Honda", "Accord")
MIN_TEXT_RATIO = 0.9
MIN_CITATION_RECALL = 0.8


def fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    sys.exit(1)


def wait_ready(proc: "subprocess.Popen[bytes]") -> None:
    for _ in range(60):
        if proc.poll() is not None:
            fail("server exited during startup")
        try:
            if httpx.get(f"http://127.0.0.1:{PORT}/", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.5)
    fail("server did not start")


def check_vin() -> None:
    vin, year, make, model = KNOWN_VIN
    r = httpx.post(f"{BASE}/vehicles/decode-vin", json={"vin": vin}, timeout=30)
    if r.status_code != 200:
        fail(f"VIN decode returned {r.status_code}: {r.text}")
    v = r.json()
    if (v["year"], v["make"], v["model"]) != (year, make, model):
        fail(f"VIN decoded to {v}, expected {year} {make} {model}")
    print(f"ok   VIN decode -> {v['year']} {v['make']} {v['model']}")


def load_qa() -> dict[str, Any]:
    path = ROOT / "baseline" / "qa.json"
    if not path.exists():
        fail("baseline/qa.json is missing: write the frozen Q&A set first (see baseline/README.md)")
    data: dict[str, Any] = json.loads(path.read_text("utf-8"))
    return data


def check_qa(qa: dict[str, Any]) -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        fail("ANTHROPIC_API_KEY is not set: the agent Q&A cannot run")
    pdf_path = Path(os.environ.get("MANUAL_PDF", qa["manual"]["path"]))
    if not pdf_path.exists():
        fail(f"manual PDF not found at {pdf_path} (set MANUAL_PDF)")
    pdf = pdf_path.read_bytes()
    digest = hashlib.sha256(pdf).hexdigest()
    if digest != qa["manual"]["sha256"]:
        fail(f"manual PDF hash {digest} does not match the baseline: wrong edition?")

    v = qa["vehicle"]
    veh = httpx.post(f"{BASE}/vehicles", json=v, timeout=30).json()
    r = httpx.post(
        f"{BASE}/vehicles/{veh['id']}/manuals/upload",
        files={"file": (pdf_path.name, pdf, "application/pdf")},
        timeout=600,
    )
    if r.status_code != 200:
        fail(f"manual import failed: {r.text}")
    m = r.json()
    ratio = m["text_pages"] / max(m["page_count"], 1)
    if ratio < MIN_TEXT_RATIO:
        fail(f"only {ratio:.0%} of pages have extractable text (need {MIN_TEXT_RATIO:.0%}); OCR needed?")
    print(f"ok   import: {m['page_count']} pages, {ratio:.0%} with text")

    hits = positives = 0
    bad_negatives: list[str] = []
    for item in qa["questions"]:
        resp = httpx.post(
            f"{BASE}/vehicles/{veh['id']}/chat",
            json={"messages": [{"role": "user", "content": item["q"]}]},
            timeout=180,
        )
        if resp.status_code != 200:
            fail(f"chat failed ({resp.status_code}): {resp.text}")
        pages = {s["page"] for s in resp.json()["sources"]}
        if item.get("negative"):
            if pages:
                bad_negatives.append(f"{item['q']!r} cited pages {sorted(pages)}")
        else:
            positives += 1
            ok = bool(pages & set(item["pages"]))
            hits += ok
            print(f"{'ok  ' if ok else 'MISS'} {item['q']!r} cited {sorted(pages)} expected {item['pages']}")
    recall = hits / max(positives, 1)
    print(f"citation recall: {hits}/{positives} = {recall:.0%} (need {MIN_CITATION_RECALL:.0%})")
    if bad_negatives:
        fail("negative questions got citations: " + "; ".join(bad_negatives))
    if recall < MIN_CITATION_RECALL:
        fail("citation recall below the card's bar")


def main() -> None:
    env = {**os.environ, "MANUALMATE_DATA": tempfile.mkdtemp(prefix="manualmate-verify-")}
    backend = ROOT / "backend"
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=backend,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        wait_ready(proc)
        check_vin()
        check_qa(load_qa())
    finally:
        proc.terminate()
    print("verify: PASS")


if __name__ == "__main__":
    main()
