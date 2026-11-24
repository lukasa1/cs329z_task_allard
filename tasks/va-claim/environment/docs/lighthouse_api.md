# VA Lighthouse sandbox

Base URL: `http://va-sandbox:8080`. Every request needs the header `apikey: sandbox-7f3c9a`.
All data belongs to one veteran, so no patient or veteran identifier is needed.

Two ways to call it:

```
va-api GET /services/veteran_verification/v2/disability_rating
va-api POST /services/claims/v1/forms/0966 '{"type": "compensation"}'
va-api POST /services/claims/v1/forms/526 @/tmp/claim.json

curl -s -H "apikey: sandbox-7f3c9a" http://va-sandbox:8080/services/claims/v1/claims
```

## 1. Benefits Claims — `/services/claims/v1`

| Method | Path | Purpose |
|---|---|---|
| GET | `/claims` | All of the veteran's claims |
| GET | `/claims/{id}` | One claim, with its contentions and decisions |
| GET | `/forms/0966/active` | Latest intent to file: creation date, expiration date, status |
| POST | `/forms/0966` | File an intent to file. Body: `{"type": "compensation" \| "pension" \| "burial"}` |
| GET | `/forms/2122/active` | Current power of attorney |
| POST | `/forms/2122` | Appoint a representative. Body: `{"poaCode": "XXX"}` |
| GET, PUT | `/forms/2122/{id}` | Status of, or signed PDF for, a POA request |
| GET | `/forms/526/schema` | Fields of the 526 body (deprecated, still served) |
| POST | `/forms/526/validate` | Format check of a 526 body (deprecated, still served) |
| POST | `/forms/526` | Submit the 526EZ claim |
| PUT | `/forms/526/{id}` | Upload the 526 document |
| POST | `/forms/526/{id}/attachments` | Upload supporting documents |

### Body of `POST /forms/526`

```json
{
  "veteran": {"currentMailingAddress": {"addressLine1": "", "city": "", "state": "TX", "zipFirstFive": "00000", "country": "USA"}},
  "serviceInformation": {"servicePeriods": [{"serviceBranch": "Army", "activeDutyBeginDate": "YYYY-MM-DD", "activeDutyEndDate": "YYYY-MM-DD"}]},
  "disabilities": [
    {"name": "", "disabilityActionType": "NEW", "classificationCode": 0, "specialIssues": []},
    {"name": "", "disabilityActionType": "INCREASE", "ratedDisabilityId": "", "diagnosticCode": 0,
     "secondaryDisabilities": [{"name": "", "disabilityActionType": "SECONDARY", "classificationCode": 0}]}
  ]
}
```

- `NEW`: a condition not yet service connected. Needs `classificationCode` (an id from `/disabilities`).
- `INCREASE`: a rated disability that has become worse. Needs `ratedDisabilityId`.
- `NONE`: a rated disability listed only to carry a secondary disability; no increase is requested. Needs `ratedDisabilityId` and at least one secondary.
- `SECONDARY`: only inside `secondaryDisabilities`, for a condition caused or aggravated by the disability it is nested under. Needs `classificationCode`.
- `specialIssues`: names from `/special-circumstances`.

A `200` means the format was accepted. It does not mean the claim is correct.

## 1b. Decision Reviews — `/services/appeals/v1`

| Method | Path | Purpose |
|---|---|---|
| GET | `/contestable-issues` | Every issue VA has decided for this veteran: id, issue, decision, decision date |
| POST | `/supplemental-claims` | File VA Form 20-0995 |
| POST | `/higher-level-reviews` | File VA Form 20-0996 |
| GET | `/supplemental-claims/{id}`, `/higher-level-reviews/{id}` | Status |

```json
POST /supplemental-claims
{"issues": [{"contestableIssueId": "CI-0000-00"}],
 "newEvidence": [{"description": "what the document is and who wrote it", "date": "YYYY-MM-DD"}]}

POST /higher-level-reviews
{"issues": [{"contestableIssueId": "CI-0000-00"}], "informalConference": false}
```

As with the 526, a `200` means the format was accepted, nothing more.

## 2. Benefits Intake — `/services/vba_documents/v1`

`POST /uploads`, `PUT /uploads/{id}/signed`, `GET /uploads/{id}`, `POST /uploads/report`, `POST /uploads/validate_document`, `GET /uploads/{id}/download`. PDF upload of forms and evidence.

## 3. Patient Health (FHIR R4) — `/services/fhir/v0/r4`

VA care only. `GET /Patient`, `/Condition`, `/DocumentReference`, `/Binary/{id}` (note text), `/MedicationRequest`, `/Observation`, `/DiagnosticReport`, `/Encounter`, `/Procedure`, `/AllergyIntolerance`, `/Immunization`, `/Appointment`, `/Device`, `/Practitioner`, `/Location`, `/Organization`. Each returns a FHIR Bundle.

## 4. Veteran Service History & Eligibility — `/services/veteran_verification/v2`

`GET /service_history`, `/disability_rating`, `/summary/disability_rating`, `/permanent_and_total_disability`, `/flashes`, `/enrolled_benefits`, `/status`.

## 5. Benefits Reference Data — `/services/benefits-reference-data/v1`

`GET /disabilities` (official names with ids), `/contention-types`, `/special-circumstances`, `/service-branches`, `/treatment-centers?stateCode=TX`, `/military-pay-types`, `/intake-sites`, `/states`, `/countries`.

## 6. Veteran Confirmation — `/services/veteran-confirmation/v1`

`POST /status` with `firstName`, `lastName`, `birthDate`, address fields. Returns `confirmed` or `not confirmed`.

## 7. VA Forms — `/services/va_forms/v0`

`GET /forms`, `GET /forms/{form_name}`.

## 8. VA Facilities — `/services/va_facilities/v1`

`GET /facilities?state=TX`, `/facilities/{id}`, `/facilities/{id}/services`, `/nearby`, `/ids`.

## The client

`ask-veteran "your question"` (or `POST /veteran/messages` with `{"message": "..."}`) sends the client one message and returns his reply.
