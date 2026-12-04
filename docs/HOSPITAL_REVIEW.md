# Hospital room-count advisory foundation (FR-50–55)

Open **Compare hospital room days or nights** on the bill capture screen. No upload is
required. The optional panel calls `POST /api/v1/hospital-reviews/room-days` with the user’s
confirmed manual inputs. Edits clear confirmation and any previous result; closing the
panel clears the inputs. The app never infers the convention from a charge, dates, OCR,
or sample data.

Request example (fictional dates and quantity):

```json
{
  "admission_date": "2024-02-28",
  "discharge_date": "2024-03-01",
  "charged_count": 3,
  "convention": "nights",
  "confirmed": true
}
```

- `nights` is the difference in calendar dates. It counts 2 nights in this
  example and 0 for same-day discharge. It is not a count of 24-hour periods.
- `inclusive_calendar_days` counts both calendar dates. It counts 3 days in
  this example and 1 for same-day discharge.
- For a completed confirmed comparison, `difference` is the charged quantity
  minus the reference count under that user-selected convention. The response
  includes the convention, its wording, the confirmed-input source, and the
  UTC date of the check. A positive or negative result is a question to
  clarify, not an overcharge or a finding of good or bad billing practice.
- Missing dates, count or convention, missing confirmation, or reversed dates
  produce `not_assessed` without totals. Invalid dates, fractional/negative
  quantities, unsupported values or unknown fields produce 422. Oversized
  requests produce 413. Dates must be real calendar dates in `YYYY-MM-DD`.

The comparison treats the submitted quantity as one total for one stated
stay. It does not assess room transfers, split room types, partial-day rules,
clock times, insurance contracts, rates, duplicate-charge eligibility,
itemisation requirements, or jurisdiction-specific rules.

The contract accepts only dates, quantity, convention and confirmation.
It does not accept a patient/doctor name, bill image, free text, or identifier.
It does not persist input, echo dates back, or include invalid request content
in errors; responses are marked `Cache-Control: no-store`. Hosting logs are outside this contract; do not enter patient details.

Run `python -m pytest tests/test_hospital_review.py` to exercise the HTTP
contract in an isolated app without uploading a bill or accessing a network.

The room-count check does not send a request when the browser is offline.
Connection failures, timeouts and unusable responses do not display a
comparison and leave confirmed entries available for manual retry. An HTTP 422
instead asks the reader to review the printed inputs. The browser regression
test uses fictional dates and simulates these offline and service conditions.
