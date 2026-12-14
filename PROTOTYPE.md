# PROTOTYPE Card — ManualMate

**Verdict:** PROTOTYPE (bootstrapped; gate green, verify red by design)   ·   Owner: jkalasinski   ·   Revised 2026-12-14

Marks: `✓ verified` · `~ assumed` · `? open`

## Idea
**One line:** Enter a car's Year/Make/Model/Trim or VIN, load its owner's manual(s), read them in-app, and ask an AI agent how to do things or what a warning light / error code means, with answers cited to manual pages.
**Job(s) it does at once:** (1) resolve a vehicle to the right manual(s); (2) answer questions grounded in those manuals. The wedge being proven is #2: cited, grounded answers beat searching a 600-page PDF by hand.

## Falsification-first
**Smallest thing that could prove this wrong:** Take one real owner's manual PDF and 15 real questions (procedures + warning lights + trouble codes). If the agent can't cite the right page for most of them, the retrieval + agent approach is dead, regardless of UI.
**How I'll try to break it:**
- Ask things the manual does *not* cover (generic OBD-II codes, other models) and check it says "not from your manual" instead of inventing a page.
- Use codes and light names that appear on many pages (P0301, "check engine") and look for wrong-page citations.
- Use a scanned or image-only PDF (no extractable text).

## `just demo` — value shape
A **real web UI** (interactivity is the point): vehicle form (YMMT tab / VIN tab), manual list with PDF viewer, and a chat panel whose citations (`[M1 p.214]`) jump the viewer to that page. One entry point: `just demo`, open `http://127.0.0.1:8000`.
Backend is FastAPI; frontend is React served as static files with vendored libraries (no build step, because Node is not installable on this machine).
**State:** built; VIN decode and model lookup `✓ verified` against live NHTSA; upload, indexing and search `✓ verified` by tests; the UI itself `? open` (never confirmed rendering correctly in a browser; a chat-layout fix is unconfirmed).

## `just verify` — E2E acceptance
- **Shape:** scripted-e2e (drive the running API), with a small frozen Q&A set. The core claim is grounded answers, so each question has an expected page.
- **Acceptance:**
  1. VIN decode of a known VIN returns the expected year/make/model (NHTSA vPIC). `✓ verified` manually (1HGCM82633A004352 → 2003 Honda Accord EX-V6) and coded in `scripts/verify.py`.
  2. Importing the fixture PDF yields > 90% of pages with extractable text.
  3. For the frozen question set, ≥ 80% of answers cite a page in the expected page set.
  4. All *negative* questions (not in manual) produce no manual citation and an explicit "not covered" statement.
- **Frozen fixture:** one public real owner's manual PDF + 15 questions (10 positive, 5 negative), each with expected page(s).
- **Obtainability:**
  - Manual PDF: `~ assumed`. Manufacturers publish free PDFs, but there is no universal API and direct URLs vary. Path: pick one make with a stable public PDF link and commit its hash, not the PDF. Fallback: user uploads their own.
  - Q&A ground truth: `? open`. Needs a human to write the 15 expected pages from the chosen manual (about an hour).
  - Anthropic API key: `? open`. Owner cannot get one yet, so the agent step has never run and **the core claim is untested**. Fallback: none that proves the claim; retrieval-only recall (does the right page rank in the top results?) can be scored without a key as a partial signal.
- **Boundary both ways:** each positive question has an adjacent negative question (for example "How do I reset the tire pressure light?" vs. the same for a feature the car lacks).
- **Real artifacts, not synthetic:** the fixture *is* a real manual; no synthetic PDFs for scoring. Add one scanned/image-only manual as a known-failure probe (expected: app reports no text rather than answering).

## Stack
Python (FastAPI, pypdf, anthropic SDK, pip venv) + React (no-build, vendored) — Python is on the approved radar and strongly typed via pydantic; PDF text extraction is simplest there. Retrieval is BM25 keyword search (exact match for codes like P0301); embeddings deferred.

## Kill criteria
- **Technical:** < 60% correct-page citations on the frozen set after tuning chunking and prompts. Then retrieval-over-PDF is the wrong approach.
- **Technical:** most real manuals turn out to be image-only or have garbled text, so OCR becomes the actual project.
- **Commercial / legal:** if there is no sustainable, licensed way to obtain manuals for arbitrary vehicles (manufacturer PDFs may not be redistributable; a licensed feed costs more than the product could earn), this stays a bring-your-own-PDF tool. Treat that as park, not ship.
- **Commercial:** OEM apps (Ford, Toyota, Honda etc.) already offer free manuals with search. If the cited-answer experience isn't clearly better in 5 side-by-side tries with real users, kill. Cheapest test: two conversations with car owners, in parallel with the build.
- **Technical/environmental:** if the agent can't be run in this environment at all (no API key available), the idea can't be falsified here; park until it can.
- Run `market-research` and `product-icp` before investing past the weekend if there is any revenue thesis.

## Exposure tripwire
Private repo only, hosted under the owner's personal GitHub account (12352-source/manualmate) by their direction. An earlier unintended copy at NDS-Central/manualmate no longer exists (confirmed 404 on 2026-12-14). Runs locally; manual text excerpts are sent to the Anthropic API to answer questions (note for data policy). The tripwire fires the moment anyone outside the team uses it, a URL is deployed, or manuals are shared. Then CI green, a committed baseline, and a gating `verify` become mandatory, and manual redistribution rights must be settled first.

## Deferred / out of scope
- **Licensed manual feed / auto-fetch of PDFs for every vehicle** — no free source; provider interface exists for later.
- **Trim-level manual selection** — vPIC doesn't list trims; trim is free text and only informs the prompt.
- **OCR for scanned manuals** — separate effort; only detect and warn.
- **Embeddings / vector search** — add only if BM25 misses the bar.
- **Live OBD-II / scan-tool connection** — hardware scope.
- **Accounts, multi-user, cloud storage** — single-user local files for now.
- **Streaming responses, mobile layout polish, image/diagram understanding** — later.
- **Frontend lint/type gate** — no Node on this machine; frontend is not covered by `just gate` (known gap).
- **Recalls/TSB lookups (NHTSA)** — plausible follow-on, not the wedge.

## Design reference (optional)
None yet.

## Sizing
~ weekend for the working loop; ~ week to tune retrieval and build the fixture.

## STATUS seed — Open
Live list is in `STATUS.md`. Current blockers: fixture manual + `baseline/qa.json`, an API key, and a browser check of the UI.
