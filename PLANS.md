# MediFair development plan

## First milestone

Build the end-to-end sample workflow using FastAPI, Jinja2 and browser JavaScript. Exercise pack MRP, pro-rata MRP, an illustrative savings reference, hospital duplicates and totals. Require each edited row to be confirmed again before analysis. Keep working data in memory and publish the checkout with tests and setup instructions.

## Next milestones

1. Verify reference sources and reuse terms. Build an effective-dated local SQLite snapshot and add a publishing validation gate. Keep real price references disabled until verified.
2. Add real-bill capture with consent, crop and redaction. Implement image and PDF handling, server-side transcription and extraction evaluation with a configured OpenAI project and cost controls.
3. Implement strict composition and clinical-tier checks, verified NPPA and device reference rules, and Kendra search. Expand the golden set and record false flags and abstentions.
4. Add PDF export, mobile accessibility and performance checks, and Cloud Run deployment once release prerequisites are satisfied. Complete the contest evidence pack and verify the judging link or runnable release.

The product target includes a live URL. The contest submission form also accepts a runnable release with setup instructions.
