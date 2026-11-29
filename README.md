# MediFair

MediFair is a medicine bill checker for Indian households. This first release uses three fictional bills to demonstrate the review, price comparison and clarification-letter flow.

## Run the demo

Requires Python 3.12 or later.

```sh
python -m venv .venv
```

Activate the virtual environment with `source .venv/bin/activate` on macOS or Linux or `.venv\Scripts\Activate.ps1` in PowerShell. Then run:

```sh
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [MediFair on localhost](http://127.0.0.1:8000), choose a sample, confirm the lines and check the findings. The demo needs no model credentials. Bill edits live in browser memory, and **Clear this bill** removes the working copy. Downloading a letter creates a local file.

| Sample | What you can try |
| --- | --- |
| Monthly pharmacy bill | Compare the amount paid with the printed pack price and see a fictional savings estimate |
| Cut strip purchase | Compare the price of loose tablets with the pro-rata pack price |
| Hospital bill | Check a repeated room charge and an unreconciled bill total |

## Verify

```sh
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m playwright install chromium
python -m pytest
```

Set `MEDIFAIR_BROWSER_CHANNEL=msedge` to use installed Edge for the browser tests. See the [development plan](PLANS.md) and [contest evidence](docs/evidence/README.md) for scope and progress.

## Data and licence

The demo uses [synthetic reference data](DATA_SOURCES.md). Live bill upload, verified official datasets and production deployment are pending. Source code is licensed under [Apache-2.0](LICENSE).

MediFair is an independent project. It is not affiliated with the Government of India, NPPA, PMBI or any hospital, pharmacy or manufacturer. It provides price information, not medical advice.
