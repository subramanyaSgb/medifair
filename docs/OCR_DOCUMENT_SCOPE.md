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
