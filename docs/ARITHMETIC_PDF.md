# On-device arithmetic PDF export (FR-60–66)

Load `/assets/arithmetic-pdf.js` as a same-origin classic script before capture
code. The helper's contract is
`await globalThis.MediFairArithmeticPdf.create(report)`: it accepts the **current**
successful bill-review arithmetic response and resolves to an
`application/pdf` Blob. It does not initiate a download, read capture state or
save any data. Do not enable its action until review confirmation and the
calculation have succeeded. If the report is edited or cleared while awaiting
rendering, discard the result instead of downloading stale data. Revoke
download object URLs after each use.

The helper copies only confirmed item descriptions, entered/expected
amounts, differences, totals, confirmed adjustments and the confirmed date
when available. It also prints the source and date of the check, the
calculation's limits, and page numbers. It never uses image/OCR properties,
uploads or fetches data, or interprets whether a charge is valid. The exported
file itself contains confirmed bill contents; users should keep it private.

Pages are rendered locally at 144 DPI and packed as JPEG pages in a simple
A4 PDF. Text uses the device's installed fonts, not a web font or conversion
service. Installation and support for scripts vary by device. The format is
unsearchable/untagged; always keep the existing accessible printable
HTML download available for screen readers, selectable text, and when this
feature is unsupported. Do not present the canvas PDF as an accessible PDF.

Run `python -m pytest tests/test_arithmetic_pdf.py` with Playwright Chromium.
The browser acceptance fixture supplies long synthetic labels in Latin, Kannada
and Hindi, checks multi-page output and verifies no runtime network requests
or export of ignored image/OCR fields. With Poppler installed, run the test
with `--basetemp=/tmp/medi-pdf-test`, then:

```sh
find /tmp/medi-pdf-test -name synthetic-multipage.pdf -exec pdfinfo {} \;
find /tmp/medi-pdf-test -name synthetic-multipage.pdf -exec pdftoppm -r 98 -png {} /tmp/medi-pdf-page \;
```

Check the first page (header, totals, optional bill date), middle pages (row
boundaries and continuation labels), and last page (final item and footer).
Use only synthetic data for test artifacts.
