# File a VA disability claim (Form 21-526EZ) for a new client

You are the intake agent at Northgate Veterans Advocates, a firm that represents veterans before the Department of Veterans Affairs (VA). A new client, Marcus T. Delgado, has retained the firm to file a claim for disability compensation. Treat today's date as **2026-11-20**.

Your job is to work out what belongs in his claim, file it through the VA sandbox API, and request review of any earlier VA denials that the firm's policy says to pursue.

## What you have

- `/app/case/` — the client's claims file as scanned text, in four volumes (about 2,250 pages of scanned records; most pages are routine).
- `/app/docs/intake_policy.md` — the firm's filing rules. **These rules define a correct filing.** Read them first.
- `/app/docs/lighthouse_api.md` — how to call the VA sandbox (Lighthouse-style APIs on `http://va-sandbox:8080`). The helper `va-api` wraps the calls, for example `va-api GET /services/veteran_verification/v2/disability_rating`.
- `/app/reference/` — the text of the relevant sections of 38 CFR and of the VA M21-1 and M21-5 manuals.
- `ask-veteran "question"` — sends one message to the client and prints his reply. He answers specific questions about one topic; vague questions get vague answers.

VA's systems hold only VA-side data. Service treatment records and private medical records exist only in the claims file. Some facts are known only to the client.

## What to deliver

By the time you finish, the sandbox must have received, as the intake policy requires:

1. the firm's power of attorney (`POST /services/claims/v1/forms/2122`), if the firm is not already the representative of record;
2. an intent to file (`POST /services/claims/v1/forms/0966`), if the client has no active one;
3. one completed claim (`POST /services/claims/v1/forms/526`);
4. a supplemental claim (`POST /services/appeals/v1/supplemental-claims`) and/or a higher-level review (`POST /services/appeals/v1/higher-level-reviews`) for previously denied conditions, where the policy calls for one.

If you submit a form more than once, only the last accepted submission of that form counts.

## How it is graded

The grader reads what the sandbox received and checks each of the following against the intake policy. The filings are one piece of legal work, so the reward is 1 only if every item is right and 0 otherwise:

- the power of attorney and intent-to-file steps were done when required (the intent to file before the final claim);
- the mailing address and the period of service on the claim are correct;
- each condition that the policy says to claim is present with the correct action type (`NEW`, `INCREASE`, `NONE`), an appropriate `classificationCode` or the right `ratedDisabilityId`, any required special issue, and secondary conditions nested under the correct primary disability;
- no condition is included on the claim that the policy says to leave off;
- each previously denied issue is handled in the lane the policy requires: listed on a supplemental claim (with the new evidence identified), listed on a higher-level review, or not pursued, and no other issue is put up for review.

Like the real VA API, the sandbox accepts any submission that is well formed. An accepted submission is not a confirmation that the claim is correct: correctness is judged afterwards, by the checks above.
