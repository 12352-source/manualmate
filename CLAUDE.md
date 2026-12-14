# ManualMate

1. Read `STATUS.md` first — the Open set is the current state.
2. Run `just gate` before starting and keep it green on every increment.
3. Run `just demo` to see it, `just verify` to prove it end-to-end.
4. Run `/rapid-innovation:record` before ending the session.

Backend: `backend/` (FastAPI, venv at `backend/.venv`; use `just` recipes, not bare tools). Frontend: `frontend/`
(no-build React, vendored libs). Card: `PROTOTYPE.md`.

## Non-negotiables (from rapid-innovation)

- **Gate green ≠ correct output.** If this repo produces artifacts, one assertion
  about a produced artifact is in `test`. Code checks cannot see a broken deliverable.
- **Nothing on the delivery path is gate-exempt.** If a script produces what a human
  receives, it runs the same checks the gate does.
- **Report deltas, not absolutes.** An absolute count cannot express a regression.
- **A validator that only proves legality cannot falsify.** Ask what measurement
  would prove this wrong, and build that.
- **The moment output reaches someone outside the team, spike economics end.**
  CI, the baseline, and the artifact assertion stop being optional — see the card's
  exposure tripwire.
- **Feedback becomes a fixture before it becomes a fix.** Reproduce it in
  `baseline/` or a test first (`/rapid-innovation:iterate`), then fix; then sweep
  the bug's whole class across every surface.
