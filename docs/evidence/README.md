# Build with Codex evidence

**Verified baseline:** [MediFair v0.2.50](https://medifair.vercel.app/?screen=capture),
commit [69ff22a](https://github.com/subramanyaSgb/medifair/commit/69ff22a92088146e54573abef7a19fd7d957642f).
Evidence below separates working arithmetic, synthetic demonstrations, and
unverified production pricing. This is not a record of contest submission;
the entrant's workshop date and submission status still need confirmation.

## Eight-stage record

| Stage | What is evidenced | Still open |
| --- | --- | --- |
| Understand | [Checklist mapped to the product and technical requirements](../../TASKS.md); bill reading and arithmetic are separate from official price findings. | Confirm workshop date and submission requirements for this entrant. |
| Plan | [Development plan](../../PLANS.md), [browser/server boundary](../PRODUCTION_BOUNDARY.md), and [source status](../../DATA_SOURCES.md). | Confirm reuse rights, availability of source data, and release prerequisites. |
| Build | [Local PDF intake and redaction](../PDF_INTAKE.md), [confirmed arithmetic and PDF export](../ARITHMETIC_PDF.md), and [room-count comparison](../HOSPITAL_REVIEW.md). The three sample bills remain usable without an OCR provider. | No production price findings or imported Kendra listing; no claim of real-device compatibility. |
| Test | [PDF and consent browser tests](../../tests/test_pdf_capture.py), [half-paise API cases](../../tests/test_arithmetic_rounding.py), and [synthetic OCR evaluation](../SYNTHETIC_RECEIPT_EVALUATION.md). Baseline evidence: 175 local Python tests and 16 Node tests passed, plus the pull request checks. | Broader receipt coverage, physical Android/iOS checks, and accessibility/performance evidence. |
| Review | [PR #53](https://github.com/subramanyaSgb/medifair/pull/53) reproduces two signed-total errors and records the fix; [PR #59](https://github.com/subramanyaSgb/medifair/pull/59) proves an empty OCR editor can recover page links without another upload. | Clinical review and the reference and rule acceptance gates. |
| Document | [Setup and limits](../../README.md), [data sources](../../DATA_SOURCES.md), [local data snapshot validation](../REFERENCE_SNAPSHOT_VALIDATION.md), and this evidence index. | Document verified retention and reference refresh when confirmed. |
| Ship | [Public capture demo](https://medifair.vercel.app/?screen=capture) and a verified [health endpoint](https://medifair.vercel.app/healthz) at the stated baseline. The demo is not a v1 release and does not enable verified prices. | Confirm the intended judging link or runnable release and the submission itself. |
| Automate | [GitHub Actions](../../.github/workflows/ci.yml) runs Python lint and browser/API tests plus Node replay checks. Vercel deploys main; release checks include the served build and synthetic regression replay. | Verified reference refresh, alerting, and rollback exercise. |

## Model and automation decisions

| Work | Choice | Boundary |
| --- | --- | --- |
| Development and regression review | Codex-assisted implementation and tests; see linked pull requests for per-change evidence. | Exact model variants or reasoning settings are not inferred where unrecorded. |
| OCR on uploaded bills | [Groq vision with OCR.space fallback](../../app/extraction.py), after local preview and explicit confirmation to send an edited image. | The reader suggests text only; its output is reviewed and is not authority for a price finding. Provider retention and physical-device acceptance are not established by this record. |
| Arithmetic and sample comparison | [Decimal arithmetic on confirmed inputs](../../app/bill_review.py), with sample-only reference demonstrations separate from uploaded bills. | No official price comparison for uploaded bills until data, effective-date rules and reviewer gates pass. |
