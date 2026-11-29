# MediFair

[![CI](https://github.com/subramanyaSgb/medifair/actions/workflows/ci.yml/badge.svg)](https://github.com/subramanyaSgb/medifair/actions/workflows/ci.yml)

MediFair helps Indian households check the medicine and device charges on a bill. A family buying four tablets from a strip of ten needs to know which price applies to those four tablets. A caregiver reading a hospital bill may need to ask why the same room charge appears twice. MediFair puts the original bill beside the editable lines, shows the arithmetic behind each finding, and helps the reader ask the billing desk a specific question.

**Current milestone:** a runnable, mobile-friendly demo with three fictional bills. The entire review works locally without an API key. Real bill uploads, official price data and hosted deployment are planned. [Development plan](PLANS.md)

## Walk through a bill

Choose **Cut strip purchase**. The sample pack contains ten tablets with a printed maximum retail price (MRP) of ₹60. Four tablets account for ₹24 of that pack price. The bill shows ₹32. Confirm the line to see the ₹8 difference and the details worth checking with the seller.

Now change the amount paid to ₹24. MediFair asks you to confirm the edited line again. The price finding clears on the next check. The original receipt still shows ₹32, so you can see exactly which value you corrected.

| Sample bill | What to look for |
| --- | --- |
| Monthly pharmacy bill | One pack is billed at ₹120 against a printed ₹100. A separate line illustrates ₹59 in possible savings using a fictional reference product. |
| Cut strip purchase | The comparison uses the number of loose tablets sold and the number in the original pack. |
| Hospital bill | Two ₹2,500 room charges share a service date. The reviewed lines add to ₹5,250 and the printed total is ₹5,400. Each finding gives the billing desk a distinct question to answer. |

After reviewing a discrepancy, select **Draft a clarification letter**. You can edit the wording and download a text copy. The demo labels its prices and product references as fictional throughout the findings. [Data sources](DATA_SOURCES.md)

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

Open the [local bill checker](http://127.0.0.1:8000) and choose **Try a sample bill**.

## How a finding is produced

The browser holds the working copy and sends the reviewed fields to the FastAPI server when you request an analysis or letter. The server checks that every line was confirmed, then applies deterministic Python rules. For a printed-price comparison, the demo flags a charge only when it exceeds the calculated allowance by more than 1% plus ₹0.50. An unmatched medicine receives no price finding. The report identifies the rule, source, date and details that could change the interpretation. [Rule implementation](app/samples.py)

The server processes reviews in memory. **Clear this bill** removes the working copy from the page. A letter you explicitly download stays on your device. [Application routes](app/main.py)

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
