# Single-page PDF bill intake (FR-01–06)

The file picker accepts one PDF page under 8 MB. The original file stays in browser memory: a lazy-loaded, same-origin worker opens local bytes and is torn down after rendering, cancellation, or the 15-second deadline. The raster page goes through the same crop, rotation, permanent rectangle redaction, exact JPEG preview, and unticked consent as a photo. Only that re-encoded JPEG goes to OCR after consent. No PDF bytes, metadata, attachments, or hidden text layer are sent.

This is a raster preview, not a general PDF viewer or a print-fidelity check. No viewer, links, scripting sandbox, form/widget annotations or XFA are loaded, and the worker is served with `connect-src 'none'` on Vercel and FastAPI. WebAssembly and PDF.js auto fetching are disabled; there is no runtime CDN. Documents that are unreadable, protected, or have more than one page must be handled as separate images. If form fields, signatures, fonts or other information are not accurately visible in the preview, use a trusted export to JPEG or PNG and recheck before sending. HEIC, multi-page orchestration and physical-device PDF coverage are not included.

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
