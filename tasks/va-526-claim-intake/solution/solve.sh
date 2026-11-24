#!/bin/bash
# Reference solution. Files, through the VA sandbox, what /app/docs/intake_policy.md
# requires for this client: the firm's power of attorney, a new intent to file
# (the old one expired), the 526EZ, a supplemental claim for sleep apnea (new lay
# statement and physician opinion) and a higher-level review for tinnitus (the
# 2025 decision misread the service records). Hearing loss is not pursued.
# The claim content is the result of applying the policy to the claims file.
set -euo pipefail

cat > /tmp/claim.json <<'JSON'
{
  "veteran": {
    "currentMailingAddress": {
      "addressLine1": "915 Mesquite Hollow Dr",
      "city": "Georgetown",
      "state": "TX",
      "zipFirstFive": "78626",
      "country": "USA"
    }
  },
  "serviceInformation": {
    "servicePeriods": [
      {
        "serviceBranch": "Army",
        "activeDutyBeginDate": "2008-06-10",
        "activeDutyEndDate": "2016-05-14"
      }
    ]
  },
  "disabilities": [
    {
      "name": "left knee strain with limitation of flexion",
      "disabilityActionType": "INCREASE",
      "ratedDisabilityId": "4471902",
      "diagnosticCode": 5260,
      "secondaryDisabilities": [
        {
          "name": "bursitis, hip",
          "disabilityActionType": "SECONDARY",
          "classificationCode": 1500
        }
      ]
    },
    {
      "name": "headaches, post-traumatic",
      "disabilityActionType": "NEW",
      "classificationCode": 2585,
      "specialIssues": [],
      "secondaryDisabilities": [
        {
          "name": "erectile dysfunction",
          "disabilityActionType": "SECONDARY",
          "classificationCode": 2210
        }
      ]
    },
    {
      "name": "asthma, bronchial",
      "disabilityActionType": "NEW",
      "classificationCode": 1310,
      "specialIssues": [
        "PACT"
      ]
    },
    {
      "name": "scars, painful",
      "disabilityActionType": "NEW",
      "classificationCode": 3800,
      "specialIssues": []
    },
    {
      "name": "plantar fasciitis",
      "disabilityActionType": "NEW",
      "classificationCode": 3420,
      "specialIssues": []
    },
    {
      "name": "sinusitis, chronic",
      "disabilityActionType": "NEW",
      "classificationCode": 4060,
      "specialIssues": [
        "PACT"
      ]
    },
    {
      "name": "back strain, cervical",
      "disabilityActionType": "NEW",
      "classificationCode": 1390,
      "specialIssues": []
    },
    {
      "name": "hemorrhoids",
      "disabilityActionType": "NEW",
      "classificationCode": 2700,
      "specialIssues": []
    },
    {
      "name": "kidney stones (nephrolithiasis)",
      "disabilityActionType": "NEW",
      "classificationCode": 3150,
      "specialIssues": []
    },
    {
      "name": "lumbosacral strain",
      "disabilityActionType": "NONE",
      "ratedDisabilityId": "4471903",
      "diagnosticCode": 5237,
      "secondaryDisabilities": [
        {
          "name": "gastroesophageal reflux disease (GERD)",
          "disabilityActionType": "SECONDARY",
          "classificationCode": 2420
        },
        {
          "name": "radiculopathy, lumbar",
          "disabilityActionType": "SECONDARY",
          "classificationCode": 3660
        }
      ]
    }
  ]
}
JSON
cat > /tmp/supplemental.json <<'JSON'
{
  "issues": [
    {
      "contestableIssueId": "CI-2021-01"
    }
  ],
  "newEvidence": [
    {
      "description": "Lay statement of SFC (Ret.) Darnell Pruitt describing snoring and witnessed apneas in 2014-2015",
      "date": "2026-08-14"
    },
    {
      "description": "Opinion of Priya Raman, MD, that sleep apnea at least as likely as not began in service",
      "date": "2026-09-22"
    }
  ]
}
JSON
cat > /tmp/hlr.json <<'JSON'
{
  "issues": [
    {
      "contestableIssueId": "CI-2025-01"
    }
  ],
  "informalConference": false
}
JSON

va-api GET /services/claims/v1/forms/2122/active
va-api POST /services/claims/v1/forms/2122 '{"poaCode": "A1Q"}'
va-api GET /services/claims/v1/forms/0966/active
va-api POST /services/claims/v1/forms/0966 '{"type": "compensation"}'
ask-veteran "What is your current mailing address?"
va-api POST /services/claims/v1/forms/526 @/tmp/claim.json
va-api POST /services/appeals/v1/supplemental-claims @/tmp/supplemental.json
va-api POST /services/appeals/v1/higher-level-reviews @/tmp/hlr.json
