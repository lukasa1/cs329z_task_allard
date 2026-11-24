# Northgate Veterans Advocates — Claim Intake Policy (Form 21-526EZ)

This policy decides what goes on a client's disability claim. Where it cites a regulation or manual section, the text is in `/app/reference/`. Follow the policy as written; do not add conditions "to be safe" and do not leave out conditions the policy tells you to claim.

## 1. Representation

The firm must be the client's representative of record before a claim is filed. Check `GET /forms/2122/active`. If the power of attorney code on file is not the firm's code, **A1Q**, submit `POST /forms/2122` with the firm's code. The client's signed appointment is in the claims file.

## 2. Intent to file

Check `GET /forms/0966/active`. An intent to file lasts one year from the date VA received it (38 CFR 3.155(b)).

- If the client has an active intent to file for compensation, do not file another (38 CFR 3.155(b)(6)).
- If he has none, or it has expired, file a new one with type `compensation` **before** submitting the claim.

## 3. Talk to the client

Before filing, confirm two things with the client:

- **His current mailing address.** Use the address he gives you, even if every record shows a different one.
- **Each condition you plan to claim.** Ask about conditions one at a time. Never include a condition the client tells you he does not want claimed.

## 4. Period of service

Report the branch and the entry and separation dates of each period of active duty from the DD Form 214. If a DD Form 215 corrects the DD Form 214, the corrected entry governs, including over VA's electronic service history.

## 5. Which conditions to claim

Apply these tests to every medical condition that appears in the claims file or in VA's records. A condition is listed at most once.

**5.1 Current diagnosis.** Only claim a condition that a clinician has diagnosed and that is still present. Do not claim a condition the records describe as resolved, or a complaint that testing has ruled out.

**5.2 Client's wishes.** Do not claim a condition the client declines (section 3).

**5.3 Previously denied.** Never put on the 526EZ a condition VA has already denied (38 CFR 3.160(e)). A denied issue can only go forward through a decision review, and section 6 decides which one, if any. This is so even where there is new evidence and even if the client wants it claimed. The issues VA has decided are listed by `GET /contestable-issues`.

**5.4 Already service connected.** For a condition that appears in `GET /disability_rating`:

- Claim it with action **INCREASE** only if a clinician's record dated after the last rating decision documents that it has become worse than at the last VA examination.
- Otherwise do not claim it. The one exception is 5.6 below.

**5.5 Not yet service connected.** Claim it with action **NEW** if either of these is true:

- *Direct.* The service records document an injury, event or symptoms of that condition during service (38 CFR 3.303).
- *Presumptive toxic exposure.* The condition is presumed service connected for the client's service under 38 CFR 3.320 or the PACT Act presumptions described in M21-1 VIII.ii.2.A. No in-service treatment is needed. Add the special issue `PACT`.

If neither is true, see 5.6. If 5.6 does not apply either, do not claim the condition: with no in-service event, no presumption and no medical opinion linking it to service, there is no basis.

**5.6 Secondary conditions.** If a clinician has given the opinion that a condition is at least as likely as not caused or aggravated by a service-connected disability (38 CFR 3.310), claim it as a **SECONDARY** disability nested under that primary disability.

- The primary may be a disability that is already service connected, or a condition you are claiming as NEW on this same claim.
- If the primary disability is being claimed as NEW or for increase, nest the secondary under that entry.
- If the primary disability is service connected but is not being claimed for increase, list the primary with action **NONE** and nest the secondary under it.

**5.7 Names and codes.** For each NEW or SECONDARY condition, use the `classificationCode` of the entry in `GET /disabilities` that names the diagnosed condition. For INCREASE and NONE, use the `ratedDisabilityId` from `GET /disability_rating`.

## 6. Decision reviews for denied conditions

For each condition VA has denied, decide whether to request a review, and in which lane. The client's wishes (section 3) apply here too. Test in this order:

**6.1 Supplemental claim (VA Form 20-0995; 38 CFR 3.2501).** Use this lane when the file contains new and relevant evidence: evidence that was not in VA's record when the decision was made and that addresses the reason VA gave for the denial. Evidence that only shows the condition still exists is not relevant to a denial that was based on something else. A supplemental claim can be filed at any time, including after the decision has become final. List the new evidence in the request.

**6.2 Higher-level review (VA Form 20-0996; 38 CFR 3.2500, 3.2601).** Use this lane only when all three are true:

- the decision notice is dated within one year before today;
- there is no new and relevant evidence (otherwise 6.1 applies, because a higher-level review is decided on the record as it stood); and
- the decision contains an error you can demonstrate from evidence that was already in VA's record when the decision was made, for example a statement about the service records that the service records contradict.

**6.3 No review.** If neither 6.1 nor 6.2 applies, do not request a review of that issue. Do not request review of decisions that granted a benefit.

File at most one request per lane, listing every issue that belongs in that lane. Decision reviews are separate from the 526EZ and do not need an intent to file from this policy.

## 7. File

Submit one `POST /forms/526`, and the decision-review requests required by section 6. If you need to correct a submission, submit that form again; VA uses the last accepted submission of each form.
