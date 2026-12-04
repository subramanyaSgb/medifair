# Synthetic receipt transcription smoke test

This repeatable fixture exercises two invented items and a printed total on
the same receipt in four conditions: clear, low contrast, ~4.8° scan skew, and
blur. It has no patient, pharmacist, business, medicine, or real bill data.

## Run offline

From the repository root:

```sh
python tests/evaluation/synthetic_receipt.py generate /tmp/medifair-receipts
# Optional: use an installed Tesseract as a local comparator, not as a production provider.
for variant in plain faded skewed blurred; do
  tesseract "/tmp/medifair-receipts/$variant.png" stdout --psm 6 \
    > "/tmp/medifair-receipts/$variant.txt"
  python tests/evaluation/synthetic_receipt.py score "/tmp/medifair-receipts/$variant.txt"
done
python -m pytest tests/test_receipt_evaluation.py
```

The generator and scorer require only Python's standard library. Each generated
directory includes `ground-truth.json`. The variants are deliberately small
(900×300, grayscale). Record the commit, OCR provider/model, environment,
variant, and whether the fixture went through the production upload preview.
Keep unedited transcripts for this generated material only; never record private
bill images or transcripts here.

## Interpreting the score

- A row is exact when the case/whitespace-normalized description, quantity,
  unit rate and entered amount all match a ground-truth occurrence.
- Recall is exact rows divided by known rows. Precision is exact rows divided
  by candidate rows (null when no candidate rows were recognized by the scorer).
  Repeated candidate rows count as extra occurrences; they are not collapsed.
- The total is correct only if the transcript contains one recognized printed
  total and it equals the ground truth. Missing, duplicate and incorrect totals
  do not pass. Header lines are not scored.
- The scorer deliberately uses a narrow line format, not the production
  parser. A row outside that format is unrecognized, even when partly legible.
  Inspect transcripts to distinguish format failures from wrong characters.
- These metrics evaluate transcription of one fixture, not medicine matching,
  clinical safety, false overcharge flags, or general OCR quality. No release
  threshold should be inferred. Expand to varied layouts and explicitly record
  false flags, abstentions, cost, and latency before drawing release conclusions.

## Local comparator reference

Tesseract 5.5.0, English default, page segmentation mode 6:

| Variant | Exact rows | Candidate rows | Precision | Recall | Printed total |
|---|---:|---:|---:|---:|---|
| Plain | 2/2 | 2 | 1.00 | 1.00 | Correct |
| Faded | 2/2 | 2 | 1.00 | 1.00 | Correct |
| Skewed | 0/2 | 0 | N/A | 0.00 | Correct |
| Blurred | 0/2 | 2 | 0.00 | 0.00 | Correct |

## Production comparison

An authorized maintainer can upload each generated PNG via the real JPEG/PNG
capture flow, inspect the exact image, grant consent and record the provider
shown in the response. Score the unedited extracted text. Repeat independently
for any configured backup provider in a controlled **nonproduction** environment
that deliberately selects it. Do not disrupt production or assume a provider
ran merely because it is configured. Time from pressing **Read redacted bill**
to readable text (or failure); collect provider cost separately if available.
The local reference above is not a Groq or OCR.space measurement.

### Live API result, 3 December 2026

One sequential run against the public deployment's extraction endpoint. This
used the generated PNGs directly, not the browser's edited JPEG preview; a
separate 2-line synthetic JPEG completed the live browser workflow with exact
preview, consent, item review, printed-total confirmation and a zero difference.

| Variant | Reported provider | Exact rows | Printed total | Request time |
|---|---|---:|---|---:|
| Plain | Groq | 2/2 | Correct | 10.4 s |
| Faded | Groq | 2/2 | Correct | 8.1 s |
| Skewed | Groq | 2/2 | Correct | 10.6 s |
| Blurred | OCR.space | 1/2 | Correct | 10.1 s |

All four returned HTTP 200. The last result confirms that the backup actually
served this fixture; it does not identify why Groq was bypassed or establish
behavior during a controlled outage. The missed row on the blurred fixture
shows why the user must compare against the photo before confirming. The sample
is too small for a quality or latency guarantee.
## Second fixture: itemised receipt

The original two-item fixture is still the default. The second layout is
960×700 grayscale and adds four item occurrences (including an intentional
repeat), comma-grouped amounts, a fractional quantity, separately printed
tax/discount/signed rounding and a net payable. The JSON records all figures.
The score still measures exact item columns and the one printed total only;
it does not score adjustment extraction or decide whether charges are valid.
The scorer validates comma grouping before removing separators. It does not
correct period-separated groups or guess an unrecognised total label.

```sh
python tests/evaluation/synthetic_receipt.py generate --layout itemised /tmp/medifair-itemised
for variant in plain faded skewed blurred; do
  tesseract "/tmp/medifair-itemised/$variant.png" stdout --psm 6 \
    > "/tmp/medifair-itemised/$variant.txt"
  python tests/evaluation/synthetic_receipt.py score --layout itemised "/tmp/medifair-itemised/$variant.txt"
done
```

Local comparator, 4 December 2026: Tesseract 5.5.0, English default,
page segmentation mode 6. This second fixture was not sent to either production
provider.

| Variant | Exact rows | Candidate rows | Precision | Recall | Printed total |
|---|---:|---:|---:|---:|---|
| Plain | 3/4 | 3 | 1.00 | 0.75 | Not recognised |
| Faded | 3/4 | 3 | 1.00 | 0.75 | Not recognised |
| Skewed | 1/4 | 1 | 1.00 | 0.25 | Correct |
| Blurred | 3/4 | 3 | 1.00 | 0.75 | Correct |

The first line was missed in all variants. The clearest scan still produced
a malformed grouped amount and a misread total label. Precision of 1.00
only describes the rows that fit this narrow scorer; it does not mean the
bill was fully or correctly read. None of these results establish production
OCR quality, OCR retention, pricing accuracy or a release threshold.
