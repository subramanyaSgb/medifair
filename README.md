# MediFair

[![CI](https://github.com/subramanyaSgb/medifair/actions/workflows/ci.yml/badge.svg)](https://github.com/subramanyaSgb/medifair/actions/workflows/ci.yml)

MediFair helps Indian households check the medicine and device charges on a bill. A family buying four tablets from a strip of ten needs to know which price applies to those four tablets. A caregiver reading a hospital bill may need to ask why the same room charge appears twice. MediFair puts the original bill beside the editable lines, shows the arithmetic behind each finding, and helps the reader ask the billing desk a specific question.

**Release 0.2.38:** [live application](https://medifair.vercel.app) with real bill-photo redaction, OCR transcription, editable items and confirmation-gated arithmetic checks. Three fictional bills demonstrate the planned price-comparison and letter workflow. Verified medicine-price comparisons for uploaded bills are not available yet. [Development plan](PLANS.md)

The returned OCR text filters certain explicitly labeled identity rows in English, Kannada, Hindi and Telugu. It does not recognize all personal details, does not remove data already sent to providers, and does not replace redacting every page before upload.

## Walk through a bill

Open **Try a sample** and select **Hospital bill**. Review the original line text, edit any fields and confirm each line. **Check prices** opens a report with filters for price discrepancies, missing details and illustrative savings. Expand a finding to inspect its basis, then choose **Write letter** to edit, copy, share or print the clarification request.

The other samples cover a monthly pharmacy purchase and a clean bill. **Check my bill** accepts a JPEG or PNG from the file picker or the mobile camera and lets you black out personal details locally. The file picker also accepts a single-page PDF under 8 MB and renders it on the device before review. Multi-page, protected, unreadable and HEIC files are rejected with instructions; no page is silently omitted. You must preview the re-encoded JPEG before you can consent and send it to Groq; if Groq fails or is not configured, OCR.space reads those same pixels when its server-side key is available. Rotate, crop and redaction edits clear the preview and consent. The upload shows progress when the browser provides it; you can cancel a reading or retry a failed request with the inspected image. Review the extracted text, choose **Prepare bill items**, then compare each suggested item with the exact submitted photo. You can attach a photo area to an item, correct the fields, promote an unsuggested OCR line, or add a missed item. Every item needs confirmation before arithmetic runs; changing a field or photo area clears that confirmation. A single clearly labeled printed total can be suggested and compared with the item sum after separate confirmation. The arithmetic report compares quantity times unit price with the entered amount; it does not infer discounts, taxes or pack conversions. **Find a Kendra** takes a six-digit PIN and opens PMBI?s official live locator; MediFair does not yet show store records inside the app. Product references, prices and locations in this milestone are synthetic.

The [full completion checklist](TASKS.md) tracks the remaining production work and release criteria.

## Run locally

Use Python 3.12 or later and Git. From a terminal:

```sh
git clone https://github.com/subramanyaSgb/medifair.git
cd medifair
python -m venv .venv
```

Activate the environment with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS and Linux. Then install and start the application:

```sh
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open the [local bill checker](http://127.0.0.1:8000) and choose **Try a sample**. For real OCR, configure `GROQ_API_KEY` and `OCR_SPACE_API_KEY` in the server environment. Groq is primary; OCR.space runs only if Groq fails or is unconfigured. Set `MEDIFAIR_UPLOADS_DISABLED=1` to pause all OCR requests before the image is read or sent to either provider; `/healthz` reports the switch state. Remove the variable and redeploy to resume. The switch applies to each deployment instance; global quotas and bot controls still need a shared service or hosting controls. Never put either key in frontend assets or commit it to Git. Samples and confirmed-item arithmetic work without either key.

## How a finding is produced

The mobile interface keeps the working bill in browser memory. It computes findings from confirmed lines using the sample rules and reference data supplied with the design. Editing a line resets its confirmation. The findings screen breaks down each comparison and its caveats. **Clear bill** discards the working copy. [Sample rules](public/assets/medifair.js)

The earlier FastAPI implementation remains available through its versioned endpoints and the local classic interface at `/classic`. [Application routes](app/main.py)

## Verify the workflow

With the virtual environment active, run:

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m ruff check .
python -m pytest
```

The API tests cover confirmation gates, decimal arithmetic, invalid amounts, missing OCR configuration, unmatched sample medicines and letter generation. Upload browser coverage checks that edits invalidate confirmations and reports, with phone and desktop layouts. The browser test exercises the flow at 360 × 800, including editing an amount, confirming it again, downloading the edited letter and clearing the bill. [API tests](tests/test_samples.py) · [Browser test](tests/test_browser.py)

## Challenge evidence and licence

MediFair is being built for the **Build with Codex One-Month Challenge**. The evidence index links each lifecycle stage to the work in the repository and identifies what remains for release. [Evidence index](docs/evidence/README.md) · [Contributor instructions](AGENTS.md) · [Apache 2.0 licence](LICENSE)

MediFair is an independent project. It is not affiliated with the Government of India, NPPA, PMBI or any hospital, pharmacy or manufacturer. It provides price information, not medical advice.


## Release identification

Small text beside the header logo shows the loaded UI version; its tooltip identifies the deployment commit. `/healthz` exposes the server version, deployment commit, OCR configuration and backup status, and whether verified price references are available. A UI/server version mismatch adds an asterisk with a reload prompt in the tooltip. No credentials or bill data are included.

For each release, update the project version in `pyproject.toml`, the constant in `public/assets/release.js`, asset version suffixes in `public/index.html`, and the release assertion. GitHub CI must pass before merging; Vercel deploys `main` automatically.


## Install on a phone

Open the HTTPS live site in Android Chrome/Edge and choose **Install app** or **Add to Home screen** from the browser menu. On iPhone, open it in Safari and use **Share > Add to Home Screen**. The download icon on the home screen opens the browser install prompt when available, or shows these instructions.

The offline cache contains only the versioned app shell, icons and fonts. Samples work offline. Uploaded images, extracted text, bill review requests and API responses are never added to that cache. OCR and server arithmetic require a connection. New service workers wait for existing app windows to close before activation so an update does not reload a bill being reviewed. Bump the service-worker cache version and shell asset list with every release.

The primary vision reader uses Groq `qwen/qwen3.8-27b` for transcription only. OCR.space Engine 2 provides the backup. Every output requires user review; neither provider makes price decisions. Review [Groq data controls](https://console.groq.com/docs/your-data) and [OCR.space privacy policy](https://ocr.space/privacypolicy) before using real bills.
