# STATUS

_Reconcile the Open set every session. Never edit the Log._

## Open   (≤ ~7 live threads)

- [x] Fixture written: baseline/qa.json (2027 Chevrolet Bolt owner's manual, 10 positive + 5 negative questions, PDF hash recorded). Owner supplies the PDF via MANUAL_PDF
- [ ] Get `ANTHROPIC_API_KEY` set and run `just verify` for real (now only blocked on the key and MANUAL_PDF); run it more than once, model output varies
- [ ] Finish browser-checking the UI: chat layout, upload, PDF viewer, vehicle form and URL import confirmed by owner; only citation page-jumps and the new My cars list unchecked (need chat, so an API key)
- [ ] Frontend has no lint/type gate (no Node); decide whether to add one
- [ ] Exposure tripwire not fired (local only). Before sharing a URL: settle manual redistribution rights, add deploy
- [ ] Two owner conversations: is cited-answer better than the free OEM apps? (commercial kill test)
- [ ] Deploy (files prepared, NOT run): Dockerfile, .dockerignore, cloudbuild.yaml, /docs routes. Blockers: gcloud won't run here; repo is on a personal account but the platform trigger targets NDS-Central; `just verify` red (no qa.json / manual / API key); uploads are ephemeral on Cloud Run (decide where manuals live); Secret Manager `anthropic-api-key` must exist; manual redistribution rights unsettled; image never built (no Docker here)

## Feedback ledger   (iterate; one line per item)

- [x] Chat input cut off at the bottom — source: owner · reproduced-as: not reproducible in a test (frontend has no test harness; no Node) · swept: no other hard-coded viewport heights remain in styles.css; panels now sized by flex from the viewport
- [x] Ford model list included Bradford/Ashford/trailer makers — source: self-test (API) · reproduced-as: `test_models_are_filtered_to_the_exact_make` · swept: other vPIC calls (DecodeVinValues, GetMakesForVehicleType) return exact records, no substring matching
- [x] URL import looped "too many redirects" on a 300 with no Location — source: self-test · reproduced-as: `test_import_300_without_location_is_a_clear_error` (fails on pre-fix code, passes now) · swept: redirect handling now covered both ways (private-address hop blocked, public redirect followed, redirect loop capped)
- [x] Brake-warning-light question missed in retrieval (filler words outranked the topic) — source: key-free retrieval check on the real Bolt manual · reproduced-as: `test_filler_words_do_not_outrank_the_topic` + `test_tokenizer_keeps_codes_and_drops_filler` (both failed before the fix) · swept: stopword filtering applies to every query and every page through one `tokenize`, so all topics get it; rechecked all 10 positives on the real manual (no regressions in recall)
- [ ] "Go to page" box and citation jumps — source: owner request · reproduced-as: not yet (needs the owner to try page 7 on "Page jump test") · swept: not yet

## Log   (append-only — newest first)

- 2026-12-15 — saved cars: GET /api/vehicles (with manual counts) and DELETE /api/vehicles/{id} (removes its manuals too), plus a "My cars" list on the opening screen. 4 backend tests; the page code is not covered by any test and not yet seen in a browser. Chat history is still not saved. Server data is one shared list (no per-user accounts) — must be addressed before any shared deployment.

- 2026-12-15 — retrieval: added stopword filtering to the BM25 tokenizer. Measured by BM25 top-6 on the real Bolt manual vs baseline/qa.json: positives 9/10 -> 10/10 (brake warning light now rank 4; jump-start 2 -> 1; one-pedal 4 -> 3; but trailer-towing 1 -> 3, still hit). Cannot see the agent's answers/citations (no API key yet), and top-6 recall is not the card's citation metric.

- 2026-12-15 — wrote baseline/qa.json for the 2027 Chevrolet Bolt manual (332 pages, all with text). Key-free retrieval check, measured by BM25 top-6 against the expected pages on the real manual: 9/10 positives hit, brake-warning-light question missed; all 5 negatives still return high-scoring chunks (scores 9-17), so a score threshold cannot reject them. This cannot see the agent's answers or citations (no API key yet).

- 2026-12-15 — prepared deploy files without deploying (nothing run in the cloud): /docs routes (built-in API docs off), Dockerfile, .dockerignore, cloudbuild.yaml (gate -> verify -> build -> smoke -> push -> deploy). Tests read the pipeline and assert the platform invariants. Measured: YAML parses and 18 tests pass; this cannot see an image build, Cloud Build behaviour, or IAP, none of which have run.

- 2026-12-15 — iterate pass: ledgered this session's feedback; added 4 import regression tests (300 without Location, redirect to private address blocked, public redirect followed, redirect loop capped). Measured by running the new tests against pre-fix `main.py` (red) and current (green); this cannot see frontend/layout regressions (no frontend test harness).

- 2026-12-14 — added a "Go to page" box above the PDF viewer (same jump path as citations) so page jumps can be tested without chat. Not yet confirmed in a browser.

- 2026-12-14 — API-tested vehicle form + URL import: fixed model list including look-alike makes (NHTSA substring match, now filtered to exact make) and a 300-without-Location response looping as "too many redirects". Owner confirmed both work in the page. Real PDFs imported by URL OK.

- 2026-12-14 — owner confirmed the PDF viewer shows an uploaded manual in the page. Citation page-jump (#page=N) not yet exercised.

- 2026-12-14 — owner confirmed manual upload works in the page; API-level upload, PDF serving (incl. Range), non-PDF rejection and delete verified against the running server. PDF viewer panel and page-jump not yet reported.

- 2026-12-14 — owner confirmed the chat layout renders correctly in a browser (after the viewport-height fix). Rest of the UI still unchecked.

- 2026-12-14 — chat input was cut off: layout assumed a 44px header; now flex column sized to the viewport. Unconfirmed in a browser until the owner checks.

- 2026-12-14 — NDS-Central/manualmate (unintended copy) confirmed gone (404, not in org listing); `org-nds` remote removed locally. PROTOTYPE.md exposure note updated.

- 2026-12-14 — revised PROTOTYPE.md to match built state: verified items marked, API-key blocker and hosting noted, no-Node frontend gap recorded.

- 2026-12-14 — published private repo to 12352-source/manualmate (also an unintended copy at NDS-Central/manualmate, remote `org-nds`, to be deleted by owner). Chat panel layout fix (grid rows constrained, input pinned); unverified in a browser.

- 2026-12-14 — added .gitattributes pinning hooks, *.sh and justfile to LF (CRLF would break bash hooks on Windows).

- 2026-12-14 — bootstrapped: gate green on scaffold. Stack: Python (FastAPI backend; already the chosen stack and PDF tooling is simplest there). Deviations: venv + pip instead of uv (no uv; Threatlocker note); `truststore` for corporate TLS; frontend is no-build React with vendored libs because Node could not be installed.
