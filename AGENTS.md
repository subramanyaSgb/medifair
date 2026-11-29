# MediFair repository instructions

```sh
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m pytest
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Definition of done

- Trace each change to the product and technical requirements.
- Keep the sample flow runnable without model credentials or network access.
- Include the verification commands and actual results in the pull request.
- Use a pull request per vertical slice and record the Codex model and reasoning effort when known.
- Add failing acceptance coverage before implementing new behavior.

## Domain rules

- The model transcribes. Deterministic code matches items and evaluates prices.
- Require explicit user confirmation of every line before analysis.
- Record the source, date and uncertainty for each finding.
- Abstain on ambiguous matches or missing price references.
- Keep synthetic fixtures distinct from verified reference data.
- Keep bill data in memory. Never commit or log private bills, credentials or personal details.
- Provide price information only. Medicine changes belong with the prescriber.

## Code Review Rules

Check the confirmation gate, exact matching, price arithmetic, data provenance and handling of private bill data. Flag fictional references presented as official data or an apparent discrepancy presented as a confirmed violation.
