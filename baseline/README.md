# baseline/

Frozen inputs and recorded expected outputs that `just verify` diffs against.

Expected here (not yet written — see STATUS Open):
- `qa.json` — the frozen Q&A set for the chosen real owner's manual:
  `{"manual": {"path": "...", "sha256": "..."}, "vehicle": {...}, "questions": [{"q": "...", "pages": [N], "negative": false}]}`
  10 positive + 5 negative questions, each negative adjacent to a positive.
- Do NOT commit the manufacturer PDF itself (redistribution rights); commit its hash and the path to supply it.

A baseline change is a decision: land it as its own commit (`just guard` enforces this).
