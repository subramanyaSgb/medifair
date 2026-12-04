# MediFair completion checklist

This is the delivery checklist for a working application based on MF-PRD-001 and MF-TRD-001. Checked items are implemented. Each unchecked item needs implementation or recorded verification before the relevant release.

## Foundation and interface

- [x] Public GitHub repository, Apache-2.0 licence, local setup and CI.
- [x] Implement the supplied eight-screen mobile prototype.
- [x] Publish the sample application on Vercel.
- [x] Adapt the interface for mobile, tablet and desktop browsers.
- [ ] Review every screen at 320, 360, 390, 768, 1024 and 1440 pixels, including long names and validation errors.
- [ ] Keyboard navigation, modal focus management, screen-reader announcements, contrast and 200% zoom verification.
- [x] Announce arithmetic review progress, result and connection failures; retry preserves confirmed items.
- [x] Expose the loaded version and a newer-release hint as readable text, without reloading an in-progress bill.
- [ ] Complete loading, empty, offline and error-state coverage for all other services.
  - Room-count review preserves confirmed inputs through offline, disconnect and unusable-response states (FR-50–55; synthetic Chromium replay).
  - An offline crop re-read does not send a request or spend the one attempt; reconnect and renew consent (FR-06/FR-12).
  - A stalled bill arithmetic request times out without losing confirmations; manual retry only (FR-20–36).
  - A pending old PDF cannot block export of newly confirmed results or trigger a late download (FR-60–66).
  - A complete-looking response must match the submitted confirmed entries and reconcile exactly before showing a report or export (FR-20–36, FR-60–66).
  - An incomplete successful response cannot create an arithmetic report or download. Confirmed entries remain available for retry (FR-20–36, FR-60–66).
- [ ] Replace synthetic capture, Kendra and source-status behavior as each service becomes available.
- [x] Document the [production UI/API boundary](docs/PRODUCTION_BOUNDARY.md) and separate sample findings from confirmed arithmetic.
- [ ] Implement deterministic server-side production price decisions once the verified data and rule gates are met.
- [ ] Retire the older classic UI after production parity is verified.

## Capture and consent · FR-01–06

- [x] Offer a camera picker and local JPEG, PNG, PDF, and still HEIC/HEIF file intake (HEIC requires a native browser decoder; otherwise export JPEG/PNG).
- [x] Enforce the five-page PDF and 8 MB input limits after checking file content.
- [x] Show Groq and OCR.space processing and retention notices before upload, with an unticked consent checkbox after the exact-image preview.
- [x] Crop, rotate, resize to at most 1600 pixels and redact single JPEG/PNG images in the browser.
- [x] Burn redactions into pixels, strip metadata through canvas JPEG re-encoding, and require an exact outgoing-image preview before consent and upload.
- [x] Render and redact each PDF page locally, require exact JPEG previews for all pages, and restart interrupted OCR at the first unread page.
- [x] Show upload progress when available, permit cancellation while reading, and retry after network, timeout or provider failures without selecting the photo again.
- [x] If known offline, keep local previews and pause before sending the next image; renew consent and resume unchanged PDFs from the first unread page.
- [x] Reject unsupported file formats and block documents identified as prescriptions; require the user to confirm an itemised bill before OCR.
- [x] Allow keyboard-only visual blackout by whole-percent edges, repainting locally and requiring new exact-preview consent.
- [ ] Validate camera intake and native HEIC on physical Android/iOS devices, and measure prescription detection for unclear handwriting.
- [x] Keep sample flows available without paid API access.

## Extraction and review · FR-10–15

- [x] Configure server-side Groq credential and pin a documented vision model ID for transcription.
- [x] Require the strict Groq transcription schema, send inline images and bound output; reject malformed or truncated results.
- [ ] Verify production OCR retention settings and account eligibility for Zero Data Retention. Groq Chat Completions does not support a per-request `store` flag.
- [ ] Extract bill date, state, seller type, quantities, pack, batch, expiry, MRP, rate, discount, tax and totals.
- [x] Offer unambiguous labeled bill-level tax, discount and rounding OCR suggestions; for multi-page bills, limit them to the source page of a unique explicitly labeled whole-bill total. An explicit choice and confirmation are required.
- [x] Drop explicitly labeled identity rows from either OCR provider before returning text; do not log bill contents in MediFair.
- [x] Verify selected explicit English, Kannada, Hindi and Telugu identity labels with synthetic output from both OCR adapters; preserve ordinary bill lines.
- [x] Suppress explicitly labeled identity suffixes after tabs, pipes, semicolons or visibly aligned whitespace in both OCR adapters.
- [x] Keep suppressed identity text out of document classification; do not use a backup reader when the result contains only labeled identity text.
- [x] Require fresh consent before resending after an unsupported or identity-only read; preserve completed PDF pages if no edits were made.
- [x] Verify synthetic JPEG EXIF and PNG text markers, plus the original filename, are absent from the exact consented upload.
- [ ] Validate broader suppression of unlabeled, embedded, or poorly transcribed fields; on-device redaction remains required.
- [x] Flag missing/invalid core fields, per-line arithmetic, multiple total candidates and suspicious visible bill dates for manual review.
- [x] Leave narrowly recognised misread amount-due lines for manual review instead of guessing an item or total.
- [x] Keep explicit unreadable total lines in the candidate count; do not infer the amount or confuse labeled tax, discounts, or counts with the total.
- [x] Suggest unique explicitly labelled invoice or bill totals, but keep potentially post-payment balances separate for manual review.
- [x] Do not shift quantity or rate when an OCR line could have an extra numeric column; keep the original line for manual review.
- [x] Allow an optional printed date with strict calendar validation and explicit confirmation; decline to suggest it if the OCR label is generic or more than one date was read.
- [x] Replay fictional OCR amounts in CI: valid Indian and Western grouping is supported; malformed amounts and signed printed totals remain for manual review.
- [ ] Validate the remaining full extracted field set.
- [x] Allow one optional targeted retry per bill in the browser: show the exact cropped JPEG, require fresh consent and never replace confirmed values.
- [x] Keep keyboard focus and announce progress for an optional crop re-read; closing it leaves the same confirmed entries.
- [x] Attach a local item crop without dragging; the reviewed JPEG remains the source and re-reading still requires separate consent.
- [ ] Bind real extraction to editable review cards with original image crops.
- [x] Add/delete missed or incorrect lines and reset confirmation after edits.
- [x] Move focus to the relevant item or Add button after adding, promoting or removing an item; preserve other confirmations.
- [x] Reject unconfirmed lines at the production bill-review API boundary.
- [x] Show possible repeated rows without silently removing legitimate charges; resume incomplete multi-page OCR without duplicate upload of completed pages.
- [x] Keep source page numbers for suggested and manually promoted OCR lines from unedited multi-page transcription, including after OCR retry.
- [x] Link unambiguous suggested dates and totals to their PDF pages; clear the link when its value or transcription changes.
- [x] On PDF source jumps, move focus to the selected page and provide a keyboard path back to the originating review control.
- [x] Focus the review heading after preparing bill rows; do not change any confirmation.
- [x] Link invalid line amounts, quantities, printed total, and adjustments to exact correction hints without relaxing confirmation.
- [x] Restore the original PDF reading and page links before preparing items, without sending the bill again.
- [x] Flag a matching total between an explicitly labelled summary and one itemised page; never choose the amount or remove a charge.
- [ ] Evaluate other summary/detail overlaps with reliable evidence.

## Reference data

- [ ] Verify PMBI product-list and Kendra reuse permissions and record the outcome.
- [ ] Verify a licensed brand-to-composition source and its available fields.
- [ ] Verify NPPA formulation ceilings, device orders and applicable tax treatment from official documents.
- [ ] Store source URL, notification, effective interval, snapshot date, licence and hash for reference records.
- [x] Build read-only SQLite reference candidates locally from validated synthetic data; production ingestion remains disabled.
- [ ] Validate row counts, missing fields, duplicates, units and source integrity before publication.
- [x] Preserve the prior local SQLite candidate on validation or build failure.
- [ ] Retain the previous published snapshot across scheduled fetch and publication failures.
- [ ] Publish ingestion changes through reviewable pull requests.
- [ ] Show stale data and disable expired or unsupported rules.
- [ ] Schedule refreshes and alert on failures.

## Matching and price rules · FR-20–36

- [x] Parse explicitly labeled medicine identity fields offline, preserving printed brand suffixes.
- [ ] Map plain OCR and verified reference fields into the labeled representation.
- [x] Implement local exact-only candidate selection and abstain on ambiguity; keep live price matching disabled.
- [x] Resolve explicitly labeled packs versus individual units in the offline matcher.
- [x] Record an optional printed unit basis in confirmed upload reviews; unclear units stay blank and no pack conversion is inferred.
- [ ] Use decimal arithmetic and a calibrated rounding tolerance.
- [ ] Printed MRP and pro-rata cut-strip checks with verified legal basis.
- [ ] Scheduled-formulation ceilings using the bill-date reference and applicable GST.
- [ ] Stent caps and missing stent particulars.
- [ ] Knee-component caps with effective-date and expiry guards.
- [ ] Anti-cancer revised-MRP advisory and official lookup link.
- [ ] Manufacturing-date/GST-change advisory where verified.
- [ ] Show no price claim when identity, units or reference coverage are uncertain.

## Savings and clinical review · FR-40–44

- [ ] Match every ingredient, strength, salt form, dosage form, route and release type.
- [ ] Implement and clinically review Tier A suppression and Tier B/C wording.
- [ ] Exclude zero/unnotified prices and incompatible products.
- [ ] Show paid price, reference price, units, billed-quantity saving, product code and snapshot.
- [ ] Compute totals using only eligible exact matches.
- [ ] Keep prescriber guidance and stock availability wording visible.

## Hospital checks · FR-50–55

- [ ] Reconcile totals with discounts, taxes and rounding.
- [ ] Limit duplicate flags to eligible once-per-day or once-per-stay charges.
- [x] Compare confirmed room counts against stay dates and show both supported counting assumptions; no billing policy is inferred.
- [x] Associate invalid date order and room count with their fields; do not silently truncate a pasted count.
- [x] Advise users when OCR finds no itemised rows; ask them to verify the original and request a breakdown only if the bill is a summary. No finding is made from an OCR miss.
- [ ] Verify Karnataka requirements and check applicable missing particulars.
- [ ] Stretch only — optional CGHS/PM-JAY comparison with explicit benchmark wording.

## Findings, letters and reports · FR-60–66

- [x] Sample findings, filters, expansion and editable clarification letter.
- [ ] Production findings with rule, source link, notification, effective date, snapshot and caveats.
- [x] Flag arithmetic matches and differences with text and icon, not color alone; missing printed totals are not compared.
- [ ] Add verified severity semantics for future source-backed price findings.
- [x] Draft a neutral billing clarification from server-validated arithmetic, omitting item names and never sending it.
- [ ] Add source-backed request sections when verified reference rules are available.
- [x] Verify and link the NPPA’s official consumer price lookup and complaint information from Sources without transferring bill data.
- [ ] Verify other applicable complaint routes before any source-backed guidance.
- [x] Download confirmed arithmetic as a private, on-device A4 PDF with print QA and an accessible HTML alternative.
- [ ] Include primary source citations for production findings once those rules and references are verified.
- [x] Offer user-initiated file sharing where supported, with private PDF/HTML downloads and a copyable arithmetic summary.
- [ ] Verify the actual share sheet on physical Android and iOS devices.
- [x] Clear uploaded images, OCR text, edits, results and object URLs; cancel in-flight browser work with a confirmation dialog. Already-delivered provider uploads or downloads cannot be recalled.

## Kendra finder and platform · FR-70–75

- [ ] Replace example Kendras with verified PIN/district records.
- [ ] Exclude contact-person names during ingestion.
- [ ] Directions links and honest distance/stock wording.
- [ ] Publish actual data-source licences, freshness and permission status.
- [x] Installable PWA with offline shell and bill-data cache exclusions.
- [ ] English wording review and native-speaker-reviewed Hindi/Kannada localisation.
  - Home labels English as the current language and explains Hindi/Kannada availability without advertising a switch.
- [ ] Format money consistently and keep medicine names/citations intact.

## Security, costs and operations

- [ ] In-memory upload processing and request/body/log redaction throughout the hosting stack.
  - Built-in FastAPI request telemetry and exporter auto-configuration disabled; hosting logs are outside that setting.
- [ ] Bot verification, per-client and global quotas, concurrency and token limits.
- [ ] Spend controls, usage visibility and an upload kill switch.
- [ ] Secrets confined to deployment configuration and secret scanning enabled.
- [ ] Validate origin policy, security headers, MIME handling and prompt-injection defenses.
- [ ] Verify Vercel payload, timeout, memory and regional constraints for the real extraction pipeline.
- [x] Before sending each consented image, check for an explicit upload pause without sending bill data; keep previews and require fresh consent if paused or the check fails.
- [x] Show configured upload status and check failures on Sources; never imply provider uptime.
- [x] Clear stale upload status when Sources goes offline; reconnecting still requires a fresh manual check.
- [ ] Health reporting for source freshness, disabled rules and upstream availability.
- [ ] Scrubbed error monitoring, deployment rollback and uptime checks.
  - Repeatable [release smoke and rollback procedure](docs/RELEASE_RUNBOOK.md); production rollback and continuous monitoring have not been exercised.
- [ ] Dependency updates and production configuration documentation.

## Evaluation and release

- [ ] Unit, property, replay, API, reference-data and end-to-end suites for production behavior.
- [x] Test just below, at and above the half-paise boundary for confirmed arithmetic; zeros have no sign.
- [ ] Test reference rounding calibration, revisions, unmatched lines, Tier A suppression and legitimate repeats.
- [ ] Synthetic golden set with ground truth and blur, skew and faded-bill variants.
- [x] Evaluate a second itemised synthetic layout with grouped prices, fractional quantity and repeated legitimate rows.
- [ ] Evaluate any consented private bills outside the public repository.
- [ ] Publish measured recall, match precision, false flags, abstention, cost and latency.
- [ ] Calibrate PRD targets against measured results.
- [x] Record a repeatable [local cold-start browser baseline](docs/BROWSER_PERFORMANCE_BASELINE.md) and guard against eager PDF-engine loading.
- [ ] Verify mobile performance budgets and WCAG 2.2 AA.
- [ ] Test Android Chrome, desktop Chrome/Edge/Firefox and iOS Safari.
- [ ] Confirm permission and clinical-review release prerequisites.
- [ ] Finish all eight contest stage records, traceability and model-decision log.
- [ ] Record actual regressions and fixes with review evidence.
- [ ] Confirm workshop date and submission deadline.
- [ ] Tag a release, document setup and known limits, and verify the judge-facing URL.

## Delivery order

1. Responsive interface and usable sample workflow.
2. Real capture, redaction and confirmed extraction.
3. Verified reference snapshots, strict matching and production rules.
4. Savings, hospital checks, Kendra search and reports.
5. Security, evaluation, accessibility and release evidence.

The existing deployment is a synthetic demonstration. Completion of the unchecked production items is required before presenting results from real bills as verified comparisons.

### OCR upload implementation — 2 December 2026
- [x] Real JPEG/PNG selection with browser-only preview and rectangle redaction.
- [x] Explicit provider consent; upload only re-encoded canvas pixels.
- [x] OCR adapter and editable transcription screen; keep uploads separate from synthetic findings.
- [x] Confirm OCR.space email and configure its production API key (earlier release).
- [x] Verify a real provider request with a synthetic receipt and deploy the OCR slice.
- [ ] Add upload abuse controls.
- [x] Add a deployment upload kill switch that rejects OCR requests before reading images or calling providers and exposes its state in health reporting. Global quotas and bot verification remain open.
- [ ] Crop/rotate, structured item extraction, per-line confirmation, and verified reference matching for uploads.


### Release 0.2.0 ? bill item review
- [x] Visible release number with server-version comparison and Git commit identifier.
- [x] Editable candidate items, missing-item entry, removal, and per-line confirmation.
- [x] Invalidate confirmations and arithmetic results when entries change.
- [x] Server-side decimal arithmetic with explicit abstention on unverified reference prices.
- [ ] Validated reference datasets and exact medicine matching for price comparisons.


### Release 0.2.1 ? UI and installation
- [x] Small header release label with commit tooltip.
- [x] SVG shortcut icons and corrected corrupted currency/separator characters.
- [x] PWA manifest, maskable app icons, browser install guidance and offline sample shell.
- [x] Verify browser installability and exclude API/bill data from offline caches.
- [ ] Verify actual installation on physical Android and iPhone devices.


### Kendra finder priority ? 2 December 2026
- [x] Remove fictional Kendra cards, invented distances, and unverified stock claims.
- [x] Validate PIN input and link to PMBI's live official Kendra locator.
- [ ] Show verified store code, address, PIN and district inside MediFair. The official website endpoint currently returns HTTP 500 to direct search requests; verify reuse terms and a dependable feed first.
  - PMBI copyright page requires permission before reproducing portal material; its live listing endpoint returned HTTP 500 on 2026-12-02. Third-party listings for 560100 exist, but reuse rights and official accuracy are unverified.
- [x] Let users submit a PIN by keyboard; announce errors and clear the old result when the PIN changes.
- [ ] Provide directions for the user's selected verified store address.
- [ ] Record the official feed's licence, update time and refresh behavior; retest on mobile.


### Source disclosure correction
- [x] Remove false ?current? labels for PMBI and NPPA sample prices.
- [x] Label sample fixtures, OCR processing and official locator link accurately.
- [ ] Import and validate licensed official price records before marking any price source current.


### PWA navigation correction
- [x] Add browser history entries for app screens so the Android back gesture returns to the previous screen.
- [x] Clear stored in-memory navigation snapshots when a bill is cleared.
## Release blockers requiring an external decision

- [ ] PMBI written permission to reproduce official Kendra records and a supported feed/export. A ready-to-send request is in `docs/PMBI_DATA_PERMISSION_REQUEST.md`; do not ingest official records until permission is recorded.
- [ ] Clinical reviewer for medicine substitution tiers and patient-facing wording.
- [ ] Licensed brand-to-composition source with permission to store and publish derived matches.
- [ ] Physical Android/iPhone install and accessibility checks by device testers.


### Capture editing ? 3 December 2026
- [x] Rotate and crop a single JPEG/PNG before OCR; image edits reset consent and review results.
- [x] Resize the preview to at most 1600 pixels on its longest side and re-encode outgoing JPEG pixels.
- [x] Multi-page PDF and browser-supported HEIC processing with exact outgoing-image review; see physical-device coverage above.
- [x] Groq vision evaluation with a synthetic receipt after deployment; the exposed key has been revoked and replaced in Vercel. On 3 December 2026, production v0.2.7 returned HTTP 200, transcribed the synthetic test item and required user review.
- [x] OCR.space Engine 2 backup after Groq failure, with server-side keys, a shared consent gate, and provider-specific data notice.
- [x] Verify production v0.2.8 with a synthetic image: Groq returned HTTP 200, text and review mode; `/healthz` confirmed the OCR.space backup key is configured on 3 December 2026.
- [ ] Verify automatic OCR.space fallback against a synthetic image during a controlled Groq outage in production.
- [x] Review the exact submitted JPEG beside editable item cards; let users attach an image area, promote unsuggested OCR lines, and reset confirmation after edits or a changed area. Require a check of remaining OCR lines before arithmetic. Image blobs remain in browser memory and are revoked when the bill is cleared.
- [x] Offer a mobile camera file input through the same redaction and exact-preview flow, allow selecting the same file again, and explain unsupported PDF/HEIC selections. PDF/HEIC processing and handwritten-prescription detection remain open above.
- [x] Suggest a single explicitly labeled printed bill total, require its photo confirmation, and compare it with the sum of confirmed item amounts using decimal arithmetic. State that taxes, discounts and other charges may explain a difference.
- [x] Ask Groq to transcribe a visibly printed total row without calculating one, so the review suggestion can use the original bill text.

### Photo file validation
- [x] Accept genuine JPEG/PNG from file providers that leave the MIME type blank or generic, reject type/content mismatches, and clear the previous photo and consent on replacement. Browser regression covers both valid generic MIME and invalid replacements. Later updates also support PDFs and browser-native HEIC.

### Confirmed arithmetic export
- [x] Download a standalone, printable report for current, confirmed bill arithmetic. The export excludes the bill photo and raw OCR and does not make medicine-price claims. The browser print dialog can save it as PDF, and a dedicated PDF download is now available. Production source citations remain open.

### Keyboard and dialog navigation
- [x] Focus the new heading when navigating between screens. The clear-bill dialog defaults to Cancel, keeps keyboard focus inside, supports Escape, and restores focus after dismissal. Checks cover narrow and desktop browser viewports; full WCAG and physical-device verification are still open.

### OCR request concurrency
- [x] Limit provider reads to four concurrent requests per process, including the fallback path. A full instance sends a retryable response rather than queueing more provider calls. Global quotas and bot challenges are separate operational controls and remain open.

### Confirmed bill-level adjustments
- [x] Reconcile the printed total with separately confirmed discounts, taxes, other bill-level charges and signed rounding. Keep the legacy item-only comparison when no adjustments are supplied. This checks entered arithmetic only; duplicate charge detection and verified tax or pricing rules are still open.

### On-device PDF intake
- [x] Open up to five PDF pages from the file picker with local rendering, per-page redaction and exact JPEG previews. The original PDF never goes to OCR. Invalid, password-protected and over-limit PDFs are not sent. Native HEIC and physical-device coverage are tracked under Capture and consent.

### Repeatable fictional receipt evaluation
- [x] Add a deterministic clear, faded, skewed and blurred receipt fixture and scorer. Record the live primary/fallback readings, their exact-row scores, and the missed item in the blurred fixture. This is a small smoke test, not general OCR performance or a controlled provider outage. See [Synthetic receipt evaluation](docs/SYNTHETIC_RECEIPT_EVALUATION.md).

### Reference snapshot integrity foundation
- [x] Implement and test an offline manifest/CSV validator for provenance fields, effective dates, checksum, counts, required columns and uniqueness. Passing the validator does not indicate official approval or authorize use. Live ingestion, SQLite publication, licensed catalogues, price decisions and Kendra data remain disabled.

### Findings screen accessibility
- [x] Provide a visible heading and keyboard focus target, wrap toggle filters at narrow widths, show focus inside result cards, and announce the visible result count. Automated coverage spans six requested browser widths and the sample confirmation-to-findings flow. This is not a full WCAG or physical-device certification.
