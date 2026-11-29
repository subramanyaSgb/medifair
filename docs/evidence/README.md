# Build with Codex evidence

The challenge asks for an individual project through eight stages. Submit within one month of the workshop date. [Contest submission form](https://docs.google.com/forms/d/e/1FAIpQLScmhNGybHj5MBDIqfYy_u_bZWBR7xec9_VbiInaSVbRYESVjg/viewform)

| Stage | Evidence for the sample milestone | Remaining |
| --- | --- | --- |
| Understand | Read the supplied MediFair product and technical requirements and confirmed the submission requirements | Confirm the entrant's workshop date |
| Plan | [Development plan](../../PLANS.md) | Validate source access, reuse terms and deployment prerequisites |
| Build | [Sample rules and fixtures](../../app/samples.py), editable review and findings | Live intake, reference matching, Kendra lookup and reporting |
| Test | [API acceptance tests](../../tests/test_samples.py) and [mobile browser tests](../../tests/test_browser.py) | Extraction evaluation, accessibility and performance |
| Review | Checked the confirmation gate, decimal arithmetic and data provenance for the sample slice | Codex pull request review and clinical review |
| Document | [Setup instructions](../../README.md) and [data sources](../../DATA_SOURCES.md) | Evaluation and operational documentation |
| Ship | Public GitHub repository with runnable local demo | Public demo and v1 release |
| Automate | [GitHub Actions](../../.github/workflows/ci.yml) runs lint and tests | Verified reference-source refresh |

## Codex model decision log

| Work | Tool | Decision |
| --- | --- | --- |
| Requirements review, implementation and test iteration | GPT-6 via Codex | Implement a deterministic synthetic flow before introducing paid transcription or real price references |
| OCR and model comparisons | Pending | Evaluate candidate models on synthetic and consented private data before enabling uploads |

The exact Codex model variant and reasoning setting were unavailable in this session. No external model call was used by the demo.
