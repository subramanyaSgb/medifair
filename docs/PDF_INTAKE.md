# Private PDF and HEIC bill intake (FR-01–06)

The file picker accepts PDFs of one to five pages and input files up to 8 MB. JPEG, PNG, PDF and supported HEIC still-image files must pass content checks before the appropriate browser decoder runs. Camera capture uses the same image intake. HEIC/HEIF requires native browser support; when it is unavailable, export to JPEG/PNG using a trusted local editor. No remote converter is used.

The original document stays in browser memory. The vendored local PDF worker renders the pages, then shuts down after completion, cancellation or a 15-second deadline. Crop, rotate and permanently redact each page separately. A new edit invalidates its exact JPEG preview and revokes the upload consent. All pages must be previewed before consent can be checked. Only those re-encoded JPEGs are sent, sequentially, after consent; no original file, metadata, attachments or hidden PDF text layer is sent. A retry with unchanged previews resumes at the first unread page. No result proceeds to arithmetic until every page has returned usable text. Check the combined text for repeated summary rows and missing lines; duplicates are not automatically resolved.

This is a raster preview, not a full PDF viewer or a print-fidelity check. No links, scripts, widget annotations or XFA are rendered, and the worker is served with `connect-src 'none'`. If fonts, fields or signatures do not appear correctly, use a trusted local export and inspect the result before sending. Corrupt, encrypted and over-limit PDFs are blocked. Browser tests use synthetic bills; physical mobile camera and native HEIC decoding are not verified here.

## Renderer provenance and updates

Vendored from Mozilla's [PDF.js v6.5.438 verified release](https://github.com/mozilla/pdf.js/releases/tag/v6.5.438). The package `pdfjs-dist@6.5.438` from the npm registry declares this SHA-512 integrity:

```
sha512-vg8Pw1x+AFKy4AMDvhuWl5cOYV8d698UoEANoFFhc79hqXDnZQqnOXoxw3HG907WHOg1JYOvLhP756boddFxpA==
```

Only `legacy/build/pdf.min.mjs`, `legacy/build/pdf.worker.min.mjs`, and the Apache 2.0 `LICENSE` are copied unchanged into `public/assets/pdfjs-6.5.438/`. No npm commands run during the application's build or at runtime. SHA-256 in the same order:

```
522ad2c83bc8a0010e7f0cc60d0892b77c8d2bf2c9702dc12288311d94270f42
b4c8353ded0d88d2e2009574a29eb4e0c3ff7e942ecdf51ef5f71566a9667f31
0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594
```

For upgrades, check Mozilla's release notes and npm advisories, verify the tarball integrity, copy the same three files into a bumped version directory, update both worker CSP routes and imports, and rerun `tests/test_pdf_capture.py`. Do not add the full viewer, sandbox, or an unpinned worker CDN.

For keyboard-only visual editing, open **Black out an area with the keyboard**,
set the four edges as whole percentages, check the outlined rectangle and apply
it. Only the current page is changed. The previous preview for that page and
consent are cleared; inspect the newly generated JPEG before agreeing to send.
These controls do not detect personal details automatically.

If you change the extracted text before preparing items, **Restore original PDF
reading** replaces your edits with the OCR text and its page links without
resending the bill. The original reading is kept only in this review session
and is discarded when you clear or replace the bill or edit the image.

If the browser already knows it is offline, MediFair does not send the
next image. It preserves local previews and completed page reads, and
requires a fresh consent check before resuming. A connection loss after
an image was sent cannot recall that image.
