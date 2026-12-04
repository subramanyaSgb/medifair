# Data sources

| Dataset | Origin | Snapshot | Terms |
| --- | --- | --- | --- |
| Sample bills and prices | Fictional data authored in `app/samples.py` | 2026-11-29 | Apache-2.0 |

The demo uses fictional product names, prices and reference identifiers. The data source list is also available at `/api/v1/sources`.

Before enabling real price findings, ingest verified official references with effective dates, source links, notification numbers, coverage and reuse terms. PMBI product and Kendra reuse permissions and clinical review are pending.


The Kendra screen links to PMBI's [official live locator](https://janaushadhi.gov.in/locate-kendra). MediFair does not currently ingest its store records. The site's direct listing endpoint returned HTTP 500 during the 2026-12-02 integration check; its reuse terms remain unverified. No distance, address or stock is inferred.


The app's Sources screen previously labelled fictional Jan Aushadhi/NPPA snapshots as current. This was inaccurate. It now distinguishes the synthetic sample fixtures, OCR.space processing, the external PMBI Kendra locator link, and official price datasets that have not been integrated. No production medicine price claim should rely on the sample references.

PMBI’s [copyright notice](https://janaushadhi.gov.in/copyright) says portal material may be reproduced free of charge after permission by email. We therefore cannot publish copied store records in MediFair until permission or another reusable source is confirmed. An independent directory lists stores for PIN 560100, but its records and reuse terms have not been accepted as an authoritative feed.

Bill-image transcription uses Groq vision after explicit consent. The server does not store uploaded images; Groq may retain inference inputs and outputs temporarily for reliability or abuse monitoring under its [data controls](https://console.groq.com/docs/your-data). The service does not use model output as a price reference.

The Sources page can check the running deployment's upload configuration. This
read sends no bill data and can distinguish a paused or unconfigured upload
service from an unreachable status endpoint. An enabled setting is not a
provider uptime check. The backup provider is OCR.space; neither OCR service
is a source of medicine prices.


The Sources screen links to [NPPA’s Pharma Sahi Daam information](https://nppa.gov.in/en/pharma_sahi_daam), checked on 4 December 2026. That public page describes NPPA’s medicine price lookup and consumer complaint route. MediFair does not submit a complaint, send bill data with this link, integrate an NPPA price dataset, or treat an arithmetic difference as proof of overcharging. Confirm the product, relevant notification and effective dates with the official source; this link is not a price finding or a substitute for the source and review gates.
