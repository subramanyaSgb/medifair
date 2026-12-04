# Cold-start browser baseline

This measures the public landing and capture entry screens on a local
instance. It does not time OCR, bill confirmation, or PDF export. No bill data
or OCR requests are involved.

## Reproduce

Start MediFair from the repository root with dependencies installed:

```sh
python -m playwright install --only-shell chromium
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```sh
python tests/evaluation/browser_baseline.py --runs 5
```

The script prints the Chromium version and per-run first contentful paint (FCP),
load time, transfer size, request count and whether the PDF engine loaded.
Each run uses a fresh 360×800 mobile viewport with 2× device scale, 4× CPU
slowdown, 150 ms simulated latency, 200,000 B/s download and 93,750 B/s upload.
Browser cache and service workers are disabled. Use the same runner and these
settings for comparisons; don't compare timings from unrelated machines.

## Recorded on 4 December 2026

MediFair v0.2.56, Chromium headless 158.0.8127.0, local Uvicorn, five cold runs
per screen. Transfer size includes HTTP headers, and this localhost run is not
representative of production compression or CDN caching.

| Screen | Median first contentful paint | Range | Transfer per run | Requests |
| --- | ---: | ---: | ---: | ---: |
| Landing | 2,268 ms | 2,256–2,292 ms | 356 KiB | 13 |
| Capture | 2,228 ms | 2,212–2,244 ms | 356 KiB | 13 |

The PDF engine did not load before file selection in any run. The PDF browser
test checks that the engine stays off the initial capture screen and loads
only after a PDF is chosen. The figures above are a baseline, not a release
budget, an LCP/INP measurement, or evidence from a physical phone. Mobile
performance budgets and device validation remain open.
