# Printed bills only (FR-01–06)

MediFair’s capture flow is for printed pharmacy or hospital bills, not
prescriptions, test reports, identity documents, or medical records. A handwritten
prescription is not a bill. Use the pharmacy or hospital's itemized bill instead.

The reader has two additional checks **after** an edited image is sent:

- Groq can report an explicitly recognizable non-bill document. The extraction
  endpoint returns `422 unsupported_document`, omits its transcription, and does
  not send that page to OCR.space. Unreadable or uncertain Groq output is treated
  as no text and can use the disclosed fallback.
- OCR.space does not supply document type or handwriting confidence. MediFair
  rejects an explicit “Prescription” or “Medical Prescription” heading only when
  there are no apparent billing markers or price amounts in the returned text.

Neither check reliably detects handwriting or every non-bill document. They
do not prevent a mistaken upload to the first OCR provider and are not a
substitute for choosing the right file and inspecting the exact redacted image
before consenting. OCR can misclassify or misread a document. Confirm every
item against the outgoing image before running the arithmetic check.

## Provider contract

The pinned Qwen vision model uses [Groq strict Structured Outputs](https://console.groq.com/docs/structured-outputs).
MediFair independently checks that the response finished normally, includes only the expected fields,
and fits the output cap. Invalid or truncated results do not reach bill review; the existing backup may
read the same consented image. A syntactically valid result is not evidence that all amounts are correct.

[Groq Chat Completions](https://console.groq.com/docs/api-reference) does not support a per-request
`store` flag. This app does not request stateful storage; that is separate from Groq's [retention policy
and account-level controls](https://console.groq.com/docs/your-data). Do not claim Zero Data Retention
without verifying the production account configuration.

## Source-photo metadata and returned text

The outgoing image comes from edited canvas pixels. In synthetic Chromium
tests, the exact preview and upload JPEG did not contain a marker placed in
the source JPEG's EXIF description or the source PNG's text chunk. The
request did not include the original filename. These cases do not establish
how every real camera encodes metadata or what was visible in the pixels.

After the selected provider reads the edited image, MediFair discards OCR
rows that start with a recognised identity label. If an explicit identity
label follows a tab, pipe, or semicolon on the same row, it retains the
earlier text but drops the entire suffix, including possible continuations.
The tests cover selected English, Kannada, Hindi and Telugu labels;
ordinary text with those separators is unchanged. This is a second safeguard
for the returned text, not a guarantee of de-identification. It does not
identify unlabeled or badly read personal text, change provider retention,
or replace local image redaction and reviewing the exact outgoing preview.

Suppressed text is not evidence of a bill. If the primary reader returns
only recognised identity text, MediFair asks for an itemised bill rather
than sending the image to the backup provider. An unreadable or genuinely
blank primary result can still follow the existing fallback. If an identity-only
read or unsupported document is rejected, sending again requires fresh
consent. With unchanged PDFs, pages that have already finished reading are
not sent again.
