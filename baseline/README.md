# baseline/

Frozen inputs and recorded expected outputs that `just verify` diffs against.

Contents:
- `qa.json` — the frozen Q&A set for the chosen real owner's manual:
  `{"manual": {"path": "...", "sha256": "..."}, "vehicle": {...}, "questions": [{"q": "...", "pages": [N], "negative": false}]}`
  10 positive + 5 negative questions, each negative adjacent to a positive.
- Do NOT commit the manufacturer PDF itself (redistribution rights); commit its hash and the path to supply it.

A baseline change is a decision: land it as its own commit (`just guard` enforces this).

## Running verify against this baseline
`qa.json` names the manual by file name and SHA-256; the PDF itself is not committed. Point `verify` at your copy:

```bash
export MANUAL_PDF="/path/to/27_CHEV_Bolt_OM_en_US_U_19985716D_2026JUL14_4P.pdf"   # PowerShell: $env:MANUAL_PDF = "..."
export ANTHROPIC_API_KEY=...
just verify
```
Page numbers in `qa.json` are PDF page indices (the numbering the viewer and agent use); printed page numbers are one lower.
