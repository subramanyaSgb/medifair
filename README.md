# MediFair

[![CI](https://github.com/subramanyaSgb/medifair/actions/workflows/ci.yml/badge.svg)](https://github.com/subramanyaSgb/medifair/actions/workflows/ci.yml)

MediFair helps Indian households check the medicine and device charges on a bill. A family buying four tablets from a strip of ten needs to know which price applies to those four tablets. A caregiver reading a hospital bill may need to ask why the same room charge appears twice. MediFair puts the original bill beside the editable lines, shows the arithmetic behind each finding, and helps the reader ask the billing desk a specific question.

**Current milestone:** a runnable, mobile-friendly demo with three fictional bills. The entire review works locally without an API key. Real bill uploads, official price data and hosted deployment are planned. [Development plan](PLANS.md)

## Walk through a bill

Open **Try a sample** and select **Hospital bill**. Review the original line text, edit any fields and confirm each line. **Check prices** opens a report with filters for price discrepancies, missing details and illustrative savings. Expand a finding to inspect its basis, then choose **Write letter** to edit, copy, share or print the clarification request.

The other samples cover a monthly pharmacy purchase and a clean bill. **Check my bill** demonstrates consent, capture and redaction with a fictional receipt. **Find a Kendra** illustrates a PIN search using sample locations. Product references, prices and locations in this milestone are synthetic.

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

Open the [local bill checker](http://127.0.0.1:8000) and choose **Try a sample**.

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

The API tests cover the confirmation gate, rounding boundaries, unmatched medicines and letter generation. The browser test exercises the flow at 360 × 800, including editing an amount, confirming it again, downloading the edited letter and clearing the bill. [API tests](tests/test_samples.py) · [Browser test](tests/test_browser.py)

## Challenge evidence and licence

MediFair is being built for the **Build with Codex One-Month Challenge**. The evidence index links each lifecycle stage to the work in the repository and identifies what remains for release. [Evidence index](docs/evidence/README.md) · [Contributor instructions](AGENTS.md) · [Apache 2.0 licence](LICENSE)

MediFair is an independent project. It is not affiliated with the Government of India, NPPA, PMBI or any hospital, pharmacy or manufacturer. It provides price information, not medical advice.
