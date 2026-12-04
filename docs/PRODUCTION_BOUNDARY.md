# Browser and API responsibilities

Scope: MF-PRD-001 / MF-TRD-001; FR-01–06, FR-10–15, FR-20–36,
FR-50–55 and FR-60–66. This describes the implemented boundary and the
rules for adding production price comparisons. It is not a price release
or a guarantee about provider retention.

| Flow | Browser | Server/provider |
| --- | --- | --- |
| Sample bills | Keep editable fictional fixtures in memory; show explicitly sample-only price findings. | Sample API and classic UI use separate fictional fixtures and routes. These endpoints do not authorize findings on real bills. |
| Real intake | Decode supported files locally. Render PDF pages, edit and redact, then show the exact re-encoded JPEG for each page before consent. | The extraction API receives an edited image, not the original PDF or camera file. Its primary and backup providers transcribe only. |
| Real arithmetic | Show editable suggestions and their provenance. Require the reader to check each item and any optional total, date or adjustments. Invalidate results after relevant edits. | The bill-review endpoint validates confirmation and decimal inputs and computes arithmetic. It does not derive a tax rate, convert packs, or assert a market or legal price. |
| Room-count check | Collect explicitly entered dates and nights/counts. | The hospital-review endpoint reports conditional date-count arithmetic, not a hospital policy or verified billing violation. |
| Export | Create reports and a clarification draft from the current confirmed review. Exclude raw OCR text and original photos. Sharing is user initiated. | No production report or letter storage endpoint; the browser does not send the draft. |
| Availability | Show upload configuration states without treating them as provider uptime; keep price references unavailable. | Health reports the deployment version and configuration. A fresh, bounded configuration check precedes each consented image upload. If paused or unknown, keep the image local and ask for fresh consent before retry. The server enforces the pause again before consuming a request body; the browser check does not guarantee provider availability. Neither route serves bill history. |

## Boundary for later price rules

- Only the server may emit real-bill price findings. It must use an approved,
  complete, effective-dated reference snapshot and the reader's confirmed
  inputs. Perform identity, units, eligibility and decimal math in the
  deterministic rules; do not accept a price conclusion from the OCR provider
  or from the browser.
- Return explicit abstention when the bill date, exact product identity, pack
  basis, effective rule, source permissions, or coverage are uncertain.
  Keep the sample code path isolated. No heuristic substitution or automatic
  upload of real data is enabled by this decision.
- Any production finding will carry its rule, source link, effective date,
  snapshot and caveat. A medicine alternative requires the clinical-review
  gate. Licensed reference publication and verified price rules stay open.
- Use [tests/test_bill_review.py](../tests/test_bill_review.py) for confirmation,
  decimal and abstention regression coverage; use
  [tests/test_pdf_capture.py](../tests/test_pdf_capture.py) for browser-only
  document intake and exact-image review. These checks do not establish
  provider data retention, device compatibility, or price-rule validity.

See [current checklist](../TASKS.md), [PDF intake](PDF_INTAKE.md) and
[data-source status](../DATA_SOURCES.md).

## Framework request telemetry

MediFair explicitly turns off FastAPI's built-in request traces, metrics, logs
and automatic exporter setup. That avoids implicit instrumentation of bill
requests and a fresh-install logging API mismatch. This does not turn off
hosting-platform logs or change OCR provider retention. The reviewed FastAPI
version is pinned in both dependency declarations. Upgrade it alongside the
request, browser and privacy regression suite. See [FastAPI's configuration
reference](https://fastapi.tiangolo.com/advanced/opentelemetry/).
