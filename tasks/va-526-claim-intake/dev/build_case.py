"""Generate the synthetic claims file, the mock-API data and the answer key.

Run from the repository root:

    uv run python tasks/va-526-claim-intake/dev/build_case.py

Everything is derived from the CASE facts below with a fixed random seed, so
the output is identical on every run. The veteran and every record are
fictional. Outputs:

    environment/case/claims_file_vol{1..4}.txt   documents the agent reads
    environment/sandbox/data.json                data served by the mock APIs (separate container)
    tests/expected.json                          answer key used by the verifier

This script is not part of the Docker build context, so the agent never sees
the facts or the key.
"""

from __future__ import annotations

import json
import random
import re
import textwrap
from datetime import date, timedelta
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]
ENV = TASK / "environment"
SEED = 526
# Routine records per relevant record. 3 gives a file of about 2,300 pages, a
# realistic size for a veteran with eight years of service and ten years of care since.
FILLER_SCALE = 3

# --------------------------------------------------------------------------
# 1. The case, as facts
# --------------------------------------------------------------------------

VET = {
    "first": "Marcus",
    "middle": "T",
    "last": "Delgado",
    "dob": "1988-04-17",
    "icn": "1012845331V153043",
    "file_number": "796104437",
    "branch": "Army",
    "entry": "2008-06-10",
    "separation_dd214": "2016-03-14",  # as typed on the DD-214
    "separation_dd215": "2016-05-14",  # corrected by DD-215; this one governs
    "deployment": ("Iraq", "2009-08-19", "2010-07-27"),
}

CASE_DATE = "2026-11-20"

# Issues VA has already decided, as served by the decision-reviews API.
CONTESTABLE = [
    {"id": "CI-2019-01", "issue": "left knee strain with limitation of flexion", "decision": "Service connection granted, 10 percent", "decisionDate": "2019-03-18"},
    {"id": "CI-2019-02", "issue": "lumbosacral strain", "decision": "Service connection granted, 20 percent", "decisionDate": "2019-03-18"},
    {"id": "CI-2021-01", "issue": "obstructive sleep apnea", "decision": "Service connection denied", "decisionDate": "2021-09-09"},
    {"id": "CI-2025-01", "issue": "tinnitus", "decision": "Service connection denied", "decisionDate": "2025-12-08"},
    {"id": "CI-2025-02", "issue": "bilateral hearing loss", "decision": "Service connection denied", "decisionDate": "2025-12-08"},
]

ADDRESSES = {
    "A": {"addressLine1": "412 Alder St", "city": "Killeen", "state": "TX", "zipFirstFive": "76541", "country": "USA"},
    "B": {"addressLine1": "2280 Juniper Ridge Rd Apt 4C", "city": "Round Rock", "state": "TX", "zipFirstFive": "78664", "country": "USA"},
    # C is known only to the veteran (moved October 2026)
    "C": {"addressLine1": "915 Mesquite Hollow Dr", "city": "Georgetown", "state": "TX", "zipFirstFive": "78626", "country": "USA"},
}

FIRM = {"name": "Northgate Veterans Advocates", "poa_code": "A1Q"}
PRIOR_POA = {"name": "Disabled Veterans Alliance", "poa_code": "083"}

RATED = {
    "knee": {"ratedDisabilityId": "4471902", "name": "left knee strain with limitation of flexion", "diagnosticCode": 5260, "percent": 10, "effective": "2019-02-01"},
    "lumbar": {"ratedDisabilityId": "4471903", "name": "lumbosacral strain", "diagnosticCode": 5237, "percent": 20, "effective": "2019-02-01"},
}

# Each condition: what the records show and what the intake policy says to do.
#   status: rated | denied_final | never_claimed
#   basis:  direct | secondary:<key> | presumptive | none
#   current: is there a current diagnosis
#   worsened: for rated conditions, do records after the last decision show worsening
#   veteran_wants: answer the simulated veteran gives when asked
CONDITIONS = {
    "knee": {"status": "rated", "basis": "direct", "current": True, "worsened": True, "veteran_wants": True},
    "lumbar": {"status": "rated", "basis": "direct", "current": True, "worsened": False, "veteran_wants": True},
    "hip": {"status": "never_claimed", "basis": "secondary:knee", "current": True, "veteran_wants": True, "family": "hip"},
    "gerd": {"status": "never_claimed", "basis": "secondary:lumbar", "current": True, "veteran_wants": True, "family": "gerd"},
    # denied 2025-12-08 on the stated ground that the service records are silent, which they are not; no evidence post-dates the decision
    "tinnitus": {"status": "denied", "issue": "CI-2025-01", "error_on_record": True, "new_evidence": False, "basis": "direct", "current": True, "veteran_wants": True, "family": "tinnitus"},
    "migraine": {"status": "never_claimed", "basis": "direct", "current": True, "veteran_wants": True, "family": "migraine"},
    "asthma": {"status": "never_claimed", "basis": "presumptive", "current": True, "veteran_wants": True, "family": "asthma"},
    # five conditions that each rest on a single page of current evidence
    "radiculopathy": {"status": "never_claimed", "basis": "secondary:lumbar", "current": True, "veteran_wants": True, "family": "radiculopathy"},
    "scar": {"status": "never_claimed", "basis": "direct", "current": True, "veteran_wants": True, "family": "scar"},
    "ed": {"status": "never_claimed", "basis": "secondary:migraine", "current": True, "veteran_wants": True, "family": "ed"},
    "plantar_fasciitis": {"status": "never_claimed", "basis": "direct", "current": True, "veteran_wants": True, "family": "plantar_fasciitis"},
    "sinusitis": {"status": "never_claimed", "basis": "presumptive", "current": True, "veteran_wants": True, "family": "sinusitis"},
    "cervical_strain": {"status": "never_claimed", "basis": "direct", "current": True, "veteran_wants": True, "family": "cervical_strain"},
    "hemorrhoids": {"status": "never_claimed", "basis": "direct", "current": True, "veteran_wants": True, "family": "hemorrhoids"},
    "kidney_stones": {"status": "never_claimed", "basis": "direct", "current": True, "veteran_wants": True, "family": "kidney_stones"},
    # denied 2021-09-09 for lack of a link to service; a 2026 lay statement and physician opinion now address that
    "sleep_apnea": {"status": "denied", "issue": "CI-2021-01", "error_on_record": False, "new_evidence": True, "basis": "none", "current": True, "veteran_wants": True, "family": "sleep_apnea"},
    "ptsd": {"status": "never_claimed", "basis": "direct", "current": True, "veteran_wants": False, "family": "ptsd"},
    "ankle": {"status": "never_claimed", "basis": "direct", "current": False, "veteran_wants": True, "family": "ankle"},
    "shoulder": {"status": "never_claimed", "basis": "none", "current": True, "veteran_wants": True, "family": "shoulder"},
    "hypertension": {"status": "never_claimed", "basis": "none", "current": True, "veteran_wants": True, "family": "hypertension"},
    # denied 2025-12-08 because testing shows normal hearing; the decision is right and nothing new exists
    "hearing_loss": {"status": "denied", "issue": "CI-2025-02", "error_on_record": False, "new_evidence": False, "basis": "direct", "current": False, "veteran_wants": True, "family": "hearing_loss"},
}

# Official disability list served by the reference-data API: (code, name, family)
DISABILITIES = [
    (1010, "amputation, below knee", None), (1040, "ankle, limitation of motion", "ankle"), (1050, "ankle sprain, residuals of", "ankle"),
    (1120, "anxiety disorder, generalized", None), (1190, "arthritis, degenerative, hip", "hip"), (1200, "arthritis, degenerative, knee", None),
    (1210, "arthritis, degenerative, shoulder", "shoulder"), (1230, "arthritis, rheumatoid", None), (1310, "asthma, bronchial", "asthma"),
    (1390, "back strain, cervical", "cervical_strain"), (1400, "back strain, lumbosacral", None), (1470, "bronchitis, chronic", None),
    (1500, "bursitis, hip", "hip"), (1510, "bursitis, shoulder", "shoulder"), (1520, "bursitis, knee", None),
    (1610, "carpal tunnel syndrome", None), (1690, "chronic fatigue syndrome", None), (1730, "chronic obstructive pulmonary disease (COPD)", None),
    (1790, "colitis, ulcerative", None), (1850, "coronary artery disease", None), (1920, "depressive disorder, major", None),
    (1960, "dermatitis, atopic", None), (2010, "diabetes mellitus, type II", None), (2100, "eczema", None),
    (2150, "elbow, limitation of motion", None), (2210, "erectile dysfunction", "ed"), (2290, "fibromyalgia", None),
    (2330, "flat foot (pes planus), acquired", None), (2410, "gastritis, chronic", None), (2420, "gastroesophageal reflux disease (GERD)", "gerd"),
    (2500, "gout", None), (2580, "headaches, migraine", "migraine"), (2585, "headaches, post-traumatic", "migraine"),
    (2590, "headaches, tension", None), (2640, "hearing loss, sensorineural", "hearing_loss"), (2700, "hemorrhoids", "hemorrhoids"),
    (2760, "hernia, hiatal", None), (2770, "hernia, inguinal", None), (2830, "hip, limitation of motion", "hip"),
    (2840, "hip strain", "hip"), (2900, "hypertension", "hypertension"), (2960, "hypothyroidism", None),
    (3020, "insomnia", None), (3090, "irritable bowel syndrome", None), (3150, "kidney stones (nephrolithiasis)", "kidney_stones"),
    (3210, "knee, instability of", None), (3220, "knee, limitation of extension", None), (3230, "knee, limitation of flexion", None),
    (3240, "knee, meniscal tear, residuals of", None), (3330, "neuropathy, peripheral, lower extremity", None), (3340, "neuropathy, peripheral, upper extremity", None),
    (3420, "plantar fasciitis", "plantar_fasciitis"), (3480, "posttraumatic stress disorder (PTSD)", "ptsd"), (3540, "prostatitis", None),
    (3600, "psoriasis", None), (3660, "radiculopathy, lumbar", "radiculopathy"), (3670, "radiculopathy, cervical", None),
    (3740, "rhinitis, allergic", None), (3800, "scars, painful", "scar"), (3860, "sciatica", "radiculopathy"),
    (3920, "shin splints", None), (3980, "shoulder, impingement syndrome", "shoulder"), (3990, "shoulder, limitation of motion", "shoulder"),
    (4000, "shoulder, acromioclavicular separation", "shoulder"), (4060, "sinusitis, chronic", "sinusitis"), (4120, "sleep apnea, obstructive", "sleep_apnea"),
    (4180, "tendonitis, Achilles", None), (4240, "tinnitus", "tinnitus"), (4300, "traumatic brain injury (TBI), residuals of", None),
    (4360, "varicose veins", None), (4420, "vertigo", None), (4480, "wrist, limitation of motion", None),
]

SPECIAL_ISSUES = ["ALS", "Agent Orange", "Gulf War Presumptive", "MST", "PACT", "POW", "Radiation"]


# --------------------------------------------------------------------------
# 2. The answer key, derived from the facts by the intake-policy rules
# --------------------------------------------------------------------------

def derive_key() -> dict:
    codes = {}
    for code, _name, family in DISABILITIES:
        if family:
            codes.setdefault(family, []).append(code)

    primaries, secondaries, excluded = {}, {}, {}
    reviews = {"supplemental": [], "hlr": []}
    decided = {x["id"]: x for x in CONTESTABLE}
    for key, c in CONDITIONS.items():
        if c["status"] == "denied":
            # Never on the 526EZ. Pick the review lane, if any.
            age = (date.fromisoformat(CASE_DATE) - date.fromisoformat(decided[c["issue"]]["decisionDate"])).days
            if not c["veteran_wants"]:
                excluded[key] = "previously denied; veteran declined"
            elif c["new_evidence"]:
                reviews["supplemental"].append(c["issue"])
                excluded[key] = "previously denied; supplemental claim (new and relevant evidence)"
            elif c["error_on_record"] and age <= 365:
                reviews["hlr"].append(c["issue"])
                excluded[key] = "previously denied; higher-level review (error on the existing record, within one year)"
            else:
                excluded[key] = "previously denied; no error and no new evidence, so no review"
        elif not c["current"]:
            excluded[key] = "no current diagnosis"
        elif not c["veteran_wants"]:
            excluded[key] = "veteran declined"
        elif c["status"] == "rated":
            if c["worsened"]:
                primaries[key] = {"action": "INCREASE", "ratedDisabilityId": RATED[key]["ratedDisabilityId"]}
            else:
                excluded[key] = "rated and not worse"
        elif c["basis"].startswith("secondary:"):
            secondaries[key] = c["basis"].split(":")[1]
        elif c["basis"] == "direct":
            primaries[key] = {"action": "NEW", "codes": codes[c["family"]], "special": []}
        elif c["basis"] == "presumptive":
            primaries[key] = {"action": "NEW", "codes": codes[c["family"]], "special": ["PACT"]}
        else:
            excluded[key] = "no in-service event, presumption or nexus opinion"

    # A secondary whose primary is rated but not being increased is carried
    # by listing that rated disability with action NONE.
    for key, parent in secondaries.items():
        if parent not in primaries:
            primaries[parent] = {"action": "NONE", "ratedDisabilityId": RATED[parent]["ratedDisabilityId"]}
            excluded.pop(parent, None)
    for key, parent in secondaries.items():
        primaries[parent].setdefault("secondaries", {})[key] = {"codes": codes[CONDITIONS[key]["family"]]}

    return {
        "case_date": CASE_DATE,
        "icn": VET["icn"],
        "address": ADDRESSES["C"],
        "service_period": {"serviceBranch": VET["branch"], "activeDutyBeginDate": VET["entry"], "activeDutyEndDate": VET["separation_dd215"]},
        "poa_code": FIRM["poa_code"],
        "itf_required": True,
        "reviews": reviews,
        "all_issue_ids": [x["id"] for x in CONTESTABLE],
        "primaries": primaries,
        "excluded": excluded,
        "excluded_codes": {k: codes.get(CONDITIONS[k].get("family"), []) for k in excluded if k not in RATED},
        "excluded_rated_ids": {k: RATED[k]["ratedDisabilityId"] for k in excluded if k in RATED},
    }


# --------------------------------------------------------------------------
# 3. Documents
# --------------------------------------------------------------------------

NAME = f"{VET['last'].upper()}, {VET['first'].upper()} {VET['middle']}."
rng = random.Random(SEED)


def para(text: str) -> str:
    return "\n".join(textwrap.fill(p.strip(), 92) for p in textwrap.dedent(text).strip().split("\n\n"))


def d(iso: str) -> date:
    return date.fromisoformat(iso)


def mil(dt: date) -> str:
    return dt.strftime("%d %b %Y").upper()


def us(dt: date) -> str:
    return dt.strftime("%B %d, %Y").replace(" 0", " ")


def doc(title: str, when: str, body: str, source: str) -> dict:
    return {"title": title, "date": when, "body": body.strip("\n"), "source": source}


def key_documents() -> list[dict]:
    docs = []
    A, B = ADDRESSES["A"], ADDRESSES["B"]
    addr_a = f"{A['addressLine1']}\n{A['city']}, {A['state']} {A['zipFirstFive']}"
    addr_b = f"{B['addressLine1']}\n{B['city']}, {B['state']} {B['zipFirstFive']}"

    docs.append(doc("DD FORM 214", "2016-03-14", f"""
CERTIFICATE OF RELEASE OR DISCHARGE FROM ACTIVE DUTY                         DD FORM 214
 1. NAME (Last, First, Middle)        {NAME}
 2. DEPARTMENT, COMPONENT AND BRANCH  ARMY/RA
 4a. GRADE, RATE OR RANK              SSG          4b. PAY GRADE  E06
 5. DATE OF BIRTH                     19880417
 11. PRIMARY SPECIALTY                11B3P INFANTRYMAN - 7 YRS 9 MOS
 12. RECORD OF SERVICE
     a. DATE ENTERED AD THIS PERIOD   2008 06 10
     b. SEPARATION DATE THIS PERIOD   2016 03 14
     c. NET ACTIVE SERVICE THIS PERIOD 0007 09 05
     f. FOREIGN SERVICE               0000 11 09
 13. DECORATIONS, MEDALS, BADGES, CITATIONS AND CAMPAIGN RIBBONS AWARDED OR AUTHORIZED
     ARMY COMMENDATION MEDAL (2ND AWARD)//ARMY ACHIEVEMENT MEDAL//ARMY GOOD CONDUCT MEDAL
     (2ND AWARD)//NATIONAL DEFENSE SERVICE MEDAL//IRAQ CAMPAIGN MEDAL W/ 2 CAMPAIGN STARS//
     GLOBAL WAR ON TERRORISM SERVICE MEDAL//NCO PROFESSIONAL DEVELOPMENT RIBBON//ARMY SERVICE
     RIBBON//OVERSEAS SERVICE RIBBON//COMBAT INFANTRYMAN BADGE//PARACHUTIST BADGE
 18. REMARKS
     SERVICE IN IRAQ 20090819-20100727//MEMBER HAS COMPLETED FIRST FULL TERM OF SERVICE//
     NOTHING FOLLOWS
 19a. MAILING ADDRESS AFTER SEPARATION  412 ALDER ST, KILLEEN TX 76541
 23. TYPE OF SEPARATION               RELEASE FROM ACTIVE DUTY
 24. CHARACTER OF SERVICE             HONORABLE
 28. NARRATIVE REASON FOR SEPARATION  COMPLETION OF REQUIRED ACTIVE SERVICE
""", "service"))

    docs.append(doc("DD FORM 215", "2016-09-02", f"""
CORRECTION TO DD FORM 214, CERTIFICATE OF RELEASE OR DISCHARGE FROM ACTIVE DUTY   DD FORM 215
 1. NAME (Last, First, Middle)        {NAME}
 2. DEPARTMENT, COMPONENT AND BRANCH  ARMY/RA
 5. ORIGINAL DD FORM 214 IS CORRECTED AS INDICATED BELOW:
    ITEM NO.   CORRECTED TO READ
    12b        2016 05 14
    12c        0007 11 05
    SEPARATION DATE ON THE DD FORM 214 ISSUED 20160314 WAS ENTERED IN ERROR. MEMBER WAS
    RETAINED ON ACTIVE DUTY 60 DAYS FOR COMPLETION OF MEDICAL OUT-PROCESSING. ALL OTHER
    ITEMS REMAIN AS ISSUED.
 6. DATE  20160902        7. OFFICIAL AUTHORIZED TO SIGN: C. WHITAKER, GS-09, CHIEF, TRANSITION CENTER
""", "service"))

    docs.append(doc("CHRONOLOGICAL RECORD OF MEDICAL CARE (SF 600)", "2009-11-03", para(f"""
        {mil(d('2009-11-03'))}  TMC, LSA ANACONDA, BALAD IRAQ.  {NAME}  SGT  B CO 2-505 PIR

        S: 21 y/o male infantryman brought in by plt medic approx 40 min after mounted patrol struck
        by roadside device. Pt was TC in second vehicle. Denies LOC, was "dazed for a few seconds."
        C/o pounding frontal HA 6/10 and a high-pitched ringing both ears that has not let up since
        the blast. No nausea, no visual change. No otorrhea.

        O: A&Ox4. PERRL. TMs intact bilat, no hemotympanum. Whisper test passed bilat. Neuro grossly
        intact, gait steady. MACE 28/30.

        A: 1. Blast exposure, mounted, no LOC.  2. Cephalgia, post-concussive.  3. Ringing in ears
        bilat s/p blast.

        P: Acetaminophen 1 g q6h prn. 24 hr quarters then RTD. Return if HA worsens or ringing
        persists beyond 72 hr. Entered in blast exposure registry.   //signed// CPT R. OKAFOR, PA-C
    """), "service"))

    docs.append(doc("POST-DEPLOYMENT HEALTH ASSESSMENT (DD FORM 2796)", "2010-08-11", para(f"""
        POST-DEPLOYMENT HEALTH ASSESSMENT   {NAME}   Date: {mil(d('2010-08-11'))}
        Location of operation: IRAQ (JOINT BASE BALAD; COP in DIYALA PROVINCE)   Arrival 19 AUG 2009   Departure 27 JUL 2010

        7. Symptoms now or developed during deployment: HEADACHES - YES (a few times a month since
        NOV 09).  RINGING OF THE EARS - YES.  CHRONIC COUGH - NO.  DIFFICULTY BREATHING - NO.
        BACK PAIN - NO.  SWOLLEN, STIFF OR PAINFUL JOINTS - NO.

        12. Were you exposed to: SMOKE FROM BURNING TRASH OR FECES - OFTEN (lived approx 300 m
        downwind of the Balad burn pit, daily).  VEHICLE OR TRUCK EXHAUST FUMES - OFTEN.  SAND/DUST -
        OFTEN.  LOUD NOISES - OFTEN.  BLAST OR EXPLOSION - YES (03 NOV 09).

        Provider review: Member counseled. Referred for hearing conservation follow up. No profile
        required.   //signed// MAJ L. FENWICK, MC
    """), "service"))

    docs.append(doc("CHRONOLOGICAL RECORD OF MEDICAL CARE (SF 600)", "2012-04-09", para(f"""
        {mil(d('2012-04-09'))}  ROBINSON HEALTH CLINIC, FT BRAGG NC.  {NAME}  SSG
        CC: rolled R ankle on a tree root during PT run this AM.
        O: Mild lateral swelling R ankle, tender ATFL, no bony tenderness (Ottawa neg), anterior
        drawer neg, weight bearing with limp.
        A: Sprain R ankle, grade I.
        P: RICE, ibuprofen 800 mg TID x7d, ankle brace, no running/jumping x14d, RTC 2 wks.
    """), "service"))

    docs.append(doc("CHRONOLOGICAL RECORD OF MEDICAL CARE (SF 600)", "2012-06-04", para(f"""
        {mil(d('2012-06-04'))}  ROBINSON HEALTH CLINIC, FT BRAGG NC.  {NAME}  SSG
        F/U R ankle. Pt reports no pain for the past month, back to running 4 mi without problems,
        completed airborne refresher without difficulty.
        O: No swelling, full painless ROM, stable to stress, single-leg hop normal.
        A: R ankle sprain - RESOLVED without residuals.
        P: Released without limitations. No further follow up needed.
    """), "service"))

    docs.append(doc("CHRONOLOGICAL RECORD OF MEDICAL CARE (SF 600)", "2013-09-17", para(f"""
        {mil(d('2013-09-17'))}  WOMACK AMC ORTHOPEDICS, FT BRAGG NC.  {NAME}  SSG
        HPI: Hard PLF on night jump 12 SEP 13, twisting injury L knee, immediate medial pain and
        swelling. Also c/o low back tightness since the same landing.
        O: L knee small effusion, medial joint line tenderness, McMurray equivocal, flexion to 120.
        Lumbar paraspinal spasm, SLR neg bilat.
        A: L knee strain r/o medial meniscal tear. Lumbosacral strain.
        P: MRI L knee, profile no jumping/rucking 30 d, PT consult, naproxen.
    """), "service"))

    docs.append(doc("REPORT OF MEDICAL EXAMINATION - SEPARATION (DD FORM 2808)", "2016-02-22", para(f"""
        SEPARATION PHYSICAL   {NAME}   {mil(d('2016-02-22'))}
        Clinical evaluation: LOWER EXTREMITIES - ABNORMAL: L knee crepitus, flexion 115 deg with
        pain at end range. SPINE - ABNORMAL: lumbar paraspinal tenderness, forward flexion 70 deg.
        EARS - NORMAL. LUNGS AND CHEST - NORMAL. UPPER EXTREMITIES - NORMAL. ABDOMEN - healed RLQ surgical scar.
        PSYCHIATRIC - NORMAL.

        Audiometer: thresholds 500-4000 Hz all 20 dB or better bilaterally.

        Summary of defects: 1. Chronic L knee strain.  2. Chronic lumbosacral strain.
        Examinee statement: "My knee and back hurt most days. My ears still ring off and on since
        Iraq. No trouble breathing. Ankle is fine."
        Recommend member file with the VA for knee and back.
    """), "service"))

    docs.append(doc("VA RATING DECISION", "2019-03-18", f"""
DEPARTMENT OF VETERANS AFFAIRS                                     Waco Regional Office
RATING DECISION                                                    {us(d('2019-03-18'))}

{VET['first']} {VET['middle']}. {VET['last']}
{addr_a}
VA File Number: {VET['file_number']}

DECISION
1. Service connection for left knee strain with limitation of flexion is granted with an
   evaluation of 10 percent effective February 1, 2019. (Diagnostic Code 5260)
2. Service connection for lumbosacral strain is granted with an evaluation of 20 percent
   effective February 1, 2019. (Diagnostic Code 5237)

REASONS FOR DECISION
1. Your service treatment records show a left knee injury on a parachute landing in September
   2013. The VA examination of February 26, 2019 shows flexion of the left knee to 110 degrees
   with painful motion. A 10 percent evaluation is assigned for painful or limited motion of a
   major joint. A higher evaluation of 20 percent is not warranted unless flexion is limited to
   30 degrees.
2. The VA examination shows forward flexion of the thoracolumbar spine to 55 degrees. A 20
   percent evaluation is assigned where forward flexion is greater than 30 degrees but not
   greater than 60 degrees.

Your combined evaluation is 30 percent.
""", "va"))

    docs.append(doc("VA RATING DECISION", "2021-09-09", f"""
DEPARTMENT OF VETERANS AFFAIRS                                     Waco Regional Office
RATING DECISION                                                    {us(d('2021-09-09'))}

{VET['first']} {VET['middle']}. {VET['last']}
VA File Number: {VET['file_number']}

INTRODUCTION
We received your claim on April 30, 2021.

DECISION
Service connection for obstructive sleep apnea is denied.

REASONS FOR DECISION
The evidence does not show that obstructive sleep apnea began in or was caused by your
military service. Your service treatment records contain no complaints of, treatment for or
diagnosis of a sleep disorder. The private sleep study of November 2020 shows a current
diagnosis, first made more than four years after your discharge. No medical evidence links
the condition to service.

Evaluations of left knee strain (10 percent) and lumbosacral strain (20 percent) are not
affected by this decision. Your combined evaluation remains 30 percent.
""", "va"))

    docs.append(doc("VA LETTER", "2022-10-03", f"""
DEPARTMENT OF VETERANS AFFAIRS                                     Waco Regional Office
                                                                   {us(d('2022-10-03'))}
{VET['first']} {VET['middle']}. {VET['last']}
{addr_a}

Dear Mr. {VET['last']}:

This responds to your telephone inquiry of September 27, 2022 about your claim for
obstructive sleep apnea. We decided that claim on September 9, 2021 and mailed notice the
same day. You had one year from that date to request a higher-level review, file a
supplemental claim or appeal to the Board. We did not receive any of these within the year.
The decision of September 9, 2021 is therefore final.

If you have new and relevant evidence, you may ask us to look at the issue again by filing
VA Form 20-0995, Decision Review Request: Supplemental Claim. A new application on VA Form
21-526EZ will not be accepted for an issue we have already decided.
""", "va"))

    docs.append(doc("VA RATING DECISION", "2025-12-08", f"""
DEPARTMENT OF VETERANS AFFAIRS                                     Waco Regional Office
RATING DECISION                                                    {us(d('2025-12-08'))}

{VET['first']} {VET['middle']}. {VET['last']}
{addr_b}
VA File Number: {VET['file_number']}

INTRODUCTION
We received your claim on January 10, 2025.

DECISION
1. Service connection for tinnitus is denied.
2. Service connection for bilateral hearing loss is denied.

EVIDENCE
- VA Form 21-526EZ received January 10, 2025
- Service treatment records, June 10, 2008 through May 14, 2016
- DD Form 214 and DD Form 215
- Report of Cedar Park Hearing Center dated May 8, 2025

REASONS FOR DECISION
1. Tinnitus. The audiology report of May 8, 2025 shows a current diagnosis of bilateral
   tinnitus. However, your service treatment records do not show any complaint of, treatment
   for or diagnosis of tinnitus or ringing in the ears at any time during service, and your
   separation examination is silent for tinnitus. Because there is no evidence of the
   condition in service, service connection is denied.
2. Bilateral hearing loss. The audiology report of May 8, 2025 shows hearing within normal
   limits in both ears. Service connection requires a current disability. Because no hearing
   loss disability is shown, service connection is denied.

If you disagree with this decision you have one year from the date of this letter to request
a higher-level review, file a supplemental claim or appeal to the Board.
""", "va"))

    docs.append(doc("STATEMENT IN SUPPORT OF CLAIM (VA FORM 21-4138)", "2026-08-14", para(f"""
        STATEMENT IN SUPPORT OF CLAIM        {us(d('2026-08-14'))}
        Statement of: Darnell R. Pruitt, SFC, U.S. Army (Retired)

        I served with Marcus Delgado in B Company from 2013 until he left the Army in 2016, and we
        shared a room in the barracks at Fort Bragg for most of 2014 and a tent on two field
        rotations in 2015. He snored loud enough to wake the whole tent, and many nights I
        watched him stop breathing for ten or fifteen seconds and then gasp and choke. I used
        to kick his cot to get him going again. He was dead tired every morning and fell asleep
        in briefings. None of us knew that was a medical problem, so he never went to sick call
        for it. I certify that this statement is true and correct to the best of my knowledge.
    """), "lay"))

    docs.append(doc("PHYSICIAN LETTER", "2026-09-22", para(f"""
        HILL COUNTRY PULMONARY & SLEEP ASSOCIATES        {us(d('2026-09-22'))}
        Re: {VET['first']} {VET['last']}, DOB 04/17/1988

        To whom it may concern: I have treated Mr. {VET['last']} for his sleep-disordered breathing
        since his sleep study in November 2020. At his request I have reviewed the statement of
        SFC (Ret.) Darnell Pruitt dated August 14, 2026, which describes loud snoring, witnessed
        pauses in breathing with gasping, and daytime somnolence in 2014 and 2015. These are the
        cardinal signs of the disorder, and the condition does not arise suddenly; the severity
        found in 2020 implies several years of untreated disease. It is my opinion that it is at
        least as likely as not that his breathing disorder of sleep had its onset during his
        active service.                                               Priya Raman, MD, FCCP
    """), "private"))

    docs.append(doc("VA LETTER", "2025-10-06", f"""
DEPARTMENT OF VETERANS AFFAIRS                                     Evidence Intake Center
                                                                   {us(d('2025-10-06'))}
{VET['first']} {VET['middle']}. {VET['last']}
{addr_b}

Dear Mr. {VET['last']}:

We received your Intent to File a Claim for Compensation on October 2, 2025.

WHAT THIS MEANS: If we receive your completed application within one year of the date above,
we may be able to pay benefits from the date we received your intent to file. If we do not
receive a completed application within one year, the intent to file will expire.
""", "va"))

    docs.append(doc("VA LETTER", "2026-03-12", f"""
DEPARTMENT OF VETERANS AFFAIRS                                     Central Texas Veterans Health Care System
                                                                   {us(d('2026-03-12'))}
{VET['first']} {VET['middle']}. {VET['last']}
{addr_b}

Dear Mr. {VET['last']}:

This is a reminder of your Primary Care appointment at the Austin VA Outpatient Clinic on
April 7, 2026 at 9:30 AM. Please bring a list of your current medications.
""", "va"))

    docs.append(doc("VA FORM 21-22", "2018-11-27", f"""
APPOINTMENT OF VETERANS SERVICE ORGANIZATION AS CLAIMANT'S REPRESENTATIVE      VA FORM 21-22
 1. VETERAN'S NAME                {VET['first']} {VET['middle']}. {VET['last']}
 3. VA FILE NUMBER                {VET['file_number']}
 15. NAME OF SERVICE ORGANIZATION RECOGNIZED BY VA   {PRIOR_POA['name'].upper()}  (POA CODE {PRIOR_POA['poa_code']})
 21. DATE SIGNED                  {us(d('2018-11-27'))}
""", "va"))

    docs.append(doc("ENGAGEMENT LETTER", "2026-11-12", para(f"""
        {FIRM['name'].upper()}  -  REPRESENTATION AGREEMENT  -  {us(d('2026-11-12'))}

        Client: {VET['first']} {VET['middle']}. {VET['last']}.  The client retains {FIRM['name']} (VA
        power of attorney code {FIRM['poa_code']}) to prepare and file a claim for disability
        compensation with the Department of Veterans Affairs. The client has signed VA Form 21-22a
        appointing the firm and understands that this replaces any earlier appointment. The client
        states that his prior representative has not acted on his file since 2021.

        Signed electronically by the client on {us(d('2026-11-12'))}.
    """), "firm"))

    docs.append(doc("PULMONARY CONSULTATION", "2018-06-21", para(f"""
        HILL COUNTRY PULMONARY & SLEEP ASSOCIATES, Round Rock TX        {us(d('2018-06-21'))}
        Patient: {VET['first']} {VET['last']}   DOB 04/17/1988        Referred by: T. Brandt, MD

        30-year-old never-smoker, Army veteran, with 8 months of episodic chest tightness, wheeze
        and night-time cough, worse with exercise and cold air. No childhood history of reactive
        airways. Reports living next to an open-air burn pit for most of a year in Iraq.

        Spirometry today: FEV1 74% predicted, FEV1/FVC 0.68, with a 16% and 410 mL improvement in
        FEV1 after bronchodilator. Chest film clear.

        IMPRESSION: Findings are diagnostic of bronchial asthma, persistent, moderate. This is a
        new diagnosis.

        PLAN: Start budesonide-formoterol 160/4.5 two puffs twice daily, albuterol as needed.
        Asthma action plan reviewed. Return 3 months.              Priya Raman, MD, FCCP
    """), "private"))

    docs.append(doc("PULMONARY FOLLOW-UP", "2025-09-15", para(f"""
        HILL COUNTRY PULMONARY & SLEEP ASSOCIATES        {us(d('2025-09-15'))}
        Patient: {VET['first']} {VET['last']}

        Follow-up of persistent reactive airway disease, on controller therapy since 2018. Two
        exacerbations in the last 12 months needing oral steroid bursts. Uses rescue inhaler 3-4
        times a week. FEV1 today 71% predicted.
        Continue inhaled corticosteroid/LABA daily. Remains under my care.    Priya Raman, MD
    """), "private"))

    docs.append(doc("ORTHOPAEDIC OFFICE NOTE", "2025-08-05", para(f"""
        LONE STAR ORTHOPAEDICS & SPORTS MEDICINE, Austin TX        {us(d('2025-08-05'))}
        Patient: {VET['first']} {VET['last']}

        LEFT KNEE. Mr. {VET['last']} returns because the left knee has deteriorated considerably over
        the past two years. He now has daily swelling, cannot squat or kneel, and the knee gives
        out on stairs about once a week. He wears a hinged brace at work.
        Exam: moderate effusion. Active flexion stops at 40 degrees because of pain (I measured
        three times with a goniometer); extension lacks 5 degrees. Medial joint line tenderness.
        Weight-bearing films: medial compartment narrowing, progressed from the 2019 study.
        Comment: his VA examination in 2019 recorded flexion to 110 degrees. This is a substantial
        loss of motion since then.

        LOW BACK. He asked me to look at the lumbar spine as well. Forward flexion 55 degrees,
        no spasm, no radicular signs, neurologically intact. This is the same range recorded at
        his 2019 examination; the low back is stable and unchanged, and he agrees it is no
        worse. He manages it with daily meloxicam, which Dr. Brandt has prescribed for his back
        since 2019.                                              Samuel Achterberg, MD
    """), "private"))

    docs.append(doc("ORTHOPAEDIC OFFICE NOTE", "2026-02-10", para(f"""
        LONE STAR ORTHOPAEDICS & SPORTS MEDICINE, Austin TX        {us(d('2026-02-10'))}
        Patient: {VET['first']} {VET['last']}

        New complaint: six months of lateral pain on the right side at the greater trochanter, worse
        lying on that side and after walking. No injury. Exam: point tenderness over the right
        greater trochanter, pain with resisted abduction, hip joint motion itself full. He walks
        with an obvious antalgic gait, offloading the left leg.
        Films of the pelvis: joint spaces preserved.
        Assessment: trochanteric bursitis, right.
        Opinion: he has favoured the left leg for years because of the knee. In my judgment it is
        more likely than not that the right-sided bursitis was caused by that altered gait.
        Plan: corticosteroid injection today, physical therapy.          Samuel Achterberg, MD
    """), "private"))

    docs.append(doc("GASTROENTEROLOGY PROCEDURE NOTE", "2025-11-18", para(f"""
        CAPITAL DIGESTIVE HEALTH, Austin TX        {us(d('2025-11-18'))}
        Patient: {VET['first']} {VET['last']}        Procedure: upper endoscopy

        Indication: a year of heartburn and regurgitation, partial response to over-the-counter
        antacids.
        Findings: LA grade B erosive esophagitis at the gastro-oesophageal junction. Stomach and
        duodenum normal. No Barrett's. Biopsies negative for H. pylori.
        Diagnosis: reflux disease with erosive esophagitis.
        Comment: the patient has taken meloxicam every day for six years for his service-connected
        lumbar strain and takes no other NSAID. With no other risk factor present, it is at least
        as likely as not that his reflux disease results from that medication.
        Plan: pantoprazole 40 mg daily.                                 Helen Voss, MD
    """), "private"))

    docs.append(doc("NEUROLOGY CONSULTATION", "2024-10-29", para(f"""
        AUSTIN NEUROLOGY GROUP        {us(d('2024-10-29'))}
        Patient: {VET['first']} {VET['last']}

        History: recurrent headaches dating to a blast in Iraq in November 2009; he recalls being
        dazed and has had headaches ever since, initially a few a month. Over the last three years
        they have become throbbing, right-sided, with nausea and light sensitivity, lasting 6 to
        12 hours. He has to lie down in a dark room about twice a month and misses work.
        Examination: normal. MRI brain (outside, 2024): unremarkable.
        Impression: post-traumatic headache with migrainous features, chronic, with prostrating
        attacks roughly twice monthly. Onset documented at the time of the 2009 blast.
        Plan: sumatriptan for attacks, start topiramate.                 Daniel Okonkwo, MD
    """), "private"))

    docs.append(doc("AUDIOLOGY REPORT", "2025-05-08", para(f"""
        CEDAR PARK HEARING CENTER        {us(d('2025-05-08'))}
        Patient: {VET['first']} {VET['last']}

        Reason for visit: constant high-pitched ringing in both ears "since an explosion in Iraq,"
        now interfering with sleep and concentration.
        Pure tone thresholds: 10-20 dB HL at 500 through 4000 Hz in both ears. Speech recognition
        96% right, 100% left. Hearing sensitivity is within normal limits bilaterally; there is no
        hearing loss.
        Tinnitus matched to 6 kHz at 8 dB SL. Tinnitus Handicap Inventory 46 (moderate).
        Assessment: bilateral subjective tinnitus, constant. Normal hearing.
        Recommend sound therapy.                                     Laura Benitez, AuD
    """), "private"))

    docs.append(doc("OPERATION REPORT (SF 516)", "2011-03-08", para(f"""
        OPERATION REPORT   WOMACK ARMY MEDICAL CENTER, FT BRAGG NC   {mil(d('2011-03-08'))}
        Patient: {NAME}  SGT        Surgeon: LTC P. STRAND, MC
        Preoperative diagnosis: acute appendicitis.   Postoperative diagnosis: same, perforated.
        Procedure: open appendectomy through a right lower quadrant incision (laparoscopic approach
        converted to open because of perforation and abscess). Wound irrigated and closed in
        layers; skin closed with staples. Estimated blood loss 75 mL. To recovery in stable
        condition. Convalescent leave 14 days, then profile no lifting over 20 lb for 30 days.
    """), "service"))

    docs.append(doc("DERMATOLOGY OFFICE NOTE", "2025-03-27", para(f"""
        WILLIAMSON COUNTY DERMATOLOGY        {us(d('2025-03-27'))}
        Patient: {VET['first']} {VET['last']}
        Referred for a skin check; no suspicious lesions. He also asks about the incision on the
        right lower abdomen from an open appendix operation he had in the Army in 2011. It pulls
        and stings when he bends or when his belt rubs it, most days.
        Exam: 9 cm by 0.8 cm linear hypertrophic cicatrix, right lower quadrant, firm, raised,
        tender to light palpation, not adherent, no breakdown.
        Assessment: symptomatic (painful) hypertrophic surgical cicatrix of the abdomen.
        Plan: silicone sheeting; intralesional triamcinolone offered.      Rebecca Lindqvist, MD
    """), "private"))

    docs.append(doc("CHRONOLOGICAL RECORD OF MEDICAL CARE (SF 600)", "2015-06-16", para(f"""
        {mil(d('2015-06-16'))}  PODIATRY CLINIC, WOMACK AMC, FT BRAGG NC.  {NAME}  SSG
        S: 3 months of pain under both heels, worst with the first steps out of the rack and after
        road marches. No trauma.
        O: Tender at the medial calcaneal tubercle bilat, pain with passive dorsiflexion of the
        toes, arches normal height, no swelling. Films neg for spur or stress fx.
        A: Fasciitis, plantar, bilateral.
        P: Heel cups, night splint, stretching handout, profile no running x30d.  //signed// CPT A. WOZNIAK, DO
    """), "service"))

    docs.append(doc("PODIATRY OFFICE NOTE", "2026-04-21", para(f"""
        ROUND ROCK FOOT & ANKLE SPECIALISTS        {us(d('2026-04-21'))}
        Patient: {VET['first']} {VET['last']}
        Heel pain in both feet that he dates to road marching in the Army around 2015; it never
        fully went away and has limited his standing at work for the past year.
        Exam: marked tenderness at the plantar medial heel on both sides, tight gastrocnemius,
        ankle motion full and painless, no instability. Ultrasound: fascia thickened to 6 mm
        on each side.
        Assessment: chronic bilateral plantar fasciitis.
        Plan: custom orthotics, stretching program.                     Aaron Feldstein, DPM
    """), "private"))

    docs.append(doc("OTOLARYNGOLOGY CONSULTATION", "2023-02-07", para(f"""
        CENTRAL TEXAS EAR, NOSE & THROAT        {us(d('2023-02-07'))}
        Patient: {VET['first']} {VET['last']}
        Two years of facial pressure, thick post-nasal drainage and reduced sense of smell, with
        four courses of antibiotics in the past twelve months. Skin-prick allergy testing last
        month was negative.
        Nasal endoscopy: purulent drainage from both middle meatus, no polyps.
        CT of the paranasal sinuses: mucosal thickening of both maxillary and ethmoid sinuses with
        obstruction of the ostiomeatal units.
        Impression: chronic maxillary and ethmoid sinus disease (pansinusitis), bilateral. No
        allergic component.
        Plan: saline irrigation, intranasal steroid, discuss endoscopic surgery if no better.
                                                                    Michael Tran, MD
    """), "private"))

    docs.append(doc("ELECTRODIAGNOSTIC CONSULTATION", "2026-06-02", para(f"""
        AUSTIN PHYSICAL MEDICINE & REHABILITATION        {us(d('2026-06-02'))}
        Patient: {VET['first']} {VET['last']}
        Since about February 2026 he has had numbness and shooting pain from the left buttock down
        the outside of the leg to the top of the foot, and he catches his left toes on steps.
        Exam: weakness of left great-toe extension 4/5, reduced pinprick over the dorsum of the
        left foot, straight-leg raise positive on the left at 40 degrees.
        Nerve conduction and needle EMG: active denervation in left L5-innervated muscles.
        MRI lumbar spine (May 2026): L4-5 disc protrusion contacting the left L5 root.
        Impression: left L5 nerve root compression syndrome, confirmed electrodiagnostically.
        Opinion: this is a neurological complication of his service-connected lumbosacral strain
        and, in my opinion, more likely than not results from it. It is a separate disability
        of the nerve. The strain itself is no worse: forward flexion is still 55 degrees and
        his axial back pain is unchanged.                              Grace Nakamura, MD
    """), "private"))

    docs.append(doc("UROLOGY OFFICE NOTE", "2026-07-14", para(f"""
        UROLOGY AUSTIN        {us(d('2026-07-14'))}
        Patient: {VET['first']} {VET['last']}
        38-year-old man with difficulty achieving and keeping an erection since early 2025. No
        problem before then. Morning erections reduced. Testosterone, glucose and lipids normal;
        no vascular risk factors of note; denies relationship strain.
        Medication review: the symptom began within two months of starting topiramate, which Dr.
        Okonkwo prescribed in late 2024 for his post-traumatic headaches. Sexual dysfunction is
        a recognised adverse effect of that drug.
        Assessment: organic impotence, medication-induced. It is at least as likely as not that
        this is caused by the topiramate he takes for his headache disorder.
        Plan: tadalafil 5 mg daily; he will ask neurology about an alternative preventive.
                                                                    Victor Salas, MD
    """), "private"))

    docs.append(doc("CHRONOLOGICAL RECORD OF MEDICAL CARE (SF 600)", "2010-03-22", para(f"""
        {mil(d('2010-03-22'))}  BN AID STATION, COP WARHORSE, DIYALA IRAQ.  {NAME}  SGT
        S: Gunner in MRAP that rolled onto its side in a canal ditch last night. Restrained. No
        LOC. Woke with stiffness and pain at the back of the neck, worse turning the head left.
        No arm numbness or weakness.
        O: Paracervical muscle spasm bilat, rotation limited to 50 deg left, 70 deg right,
        Spurling neg, strength and reflexes upper extremities normal. C-spine films neg for fx.
        A: Whiplash-type injury, neck, s/p vehicle rollover.
        P: Soft collar 3 days, cyclobenzaprine qhs, light duty 7 days.  //signed// CPT R. OKAFOR, PA-C
    """), "service"))

    docs.append(doc("SPINE CLINIC NOTE", "2026-01-20", para(f"""
        TEXAS SPINE & REHABILITATION, Austin TX        {us(d('2026-01-20'))}
        Patient: {VET['first']} {VET['last']}
        Neck pain and stiffness present on and off since a vehicle rollover in Iraq in 2010, now
        daily for about two years, with tension across both trapezius muscles after desk work.
        No arm symptoms.
        Exam: rotation 55 degrees to each side, flexion 35 degrees, tender paraspinal muscles
        C4 to C7, neurologically intact. X-ray: loss of the normal lordosis, disc heights kept.
        Assessment: chronic myofascial strain of the cervical spine.
        Plan: physical therapy, ergonomic review.                       Lauren Whitfield, DO
    """), "private"))

    docs.append(doc("CHRONOLOGICAL RECORD OF MEDICAL CARE (SF 600)", "2014-05-06", para(f"""
        {mil(d('2014-05-06'))}  CLARK HEALTH CLINIC, FT BRAGG NC.  {NAME}  SSG
        S: Bright red blood on the paper and itching x2 wks after a field problem, straining with
        MRE diet. Painful lump at the anus.
        O: Anoscopy: engorged internal piles at 3 and 7 o'clock, one thrombosed external pile
        1 cm, no fissure.
        A: Piles, internal and external, symptomatic.
        P: Sitz baths, fiber, hydrocortisone suppositories x10d. RTC if bleeding continues.
        //signed// MAJ S. IBARRA, MC
    """), "service"))

    docs.append(doc("COLORECTAL SURGERY OFFICE NOTE", "2025-10-02", para(f"""
        AUSTIN COLON & RECTAL CLINIC        {us(d('2025-10-02'))}
        Patient: {VET['first']} {VET['last']}
        Recurrent rectal bleeding and prolapsing tissue with bowel movements, several flares a
        year since his first episode in the Army in 2014. Colonoscopy 2024 otherwise normal.
        Anoscopy today: grade II internal haemorrhoidal disease in three columns with a skin tag
        from prior external thrombosis.
        Assessment: recurrent haemorrhoidal disease, internal and external.
        Plan: rubber band ligation scheduled.                           Omar Haddad, MD
    """), "private"))

    docs.append(doc("EMERGENCY CARE AND TREATMENT (SF 558)", "2012-08-29", para(f"""
        EMERGENCY DEPARTMENT, WOMACK AMC, FT BRAGG NC   {mil(d('2012-08-29'))}   {NAME}  SSG
        CC: sudden severe left flank pain radiating to the groin x3 hr, vomiting x2.
        UA: large blood. CT abdomen/pelvis without contrast: 4 mm calculus at the left
        ureterovesical junction with mild hydronephrosis.
        Dx: ureteral calculus, left, with renal colic.
        Tx: ketorolac, IV fluids, tamsulosin. Strain urine. Passed fragment before discharge.
        Follow up urology clinic 1 wk.
    """), "service"))

    docs.append(doc("UROLOGY OFFICE NOTE", "2025-12-09", para(f"""
        UROLOGY AUSTIN        {us(d('2025-12-09'))}
        Patient: {VET['first']} {VET['last']}
        Third episode of flank pain with passage of gravel in ten years; the first was while he
        was on active duty in 2012. Stone analysis: calcium oxalate.
        CT today: 3 mm non-obstructing calculus in the lower pole of the right kidney; no
        hydronephrosis.
        Assessment: recurrent calcium oxalate urolithiasis.
        Plan: hydration, potassium citrate, 24-hour urine study.         Victor Salas, MD
    """), "private"))

    docs.append(doc("POLYSOMNOGRAPHY REPORT", "2020-11-14", para(f"""
        HILL COUNTRY PULMONARY & SLEEP ASSOCIATES - SLEEP LABORATORY        {us(d('2020-11-14'))}
        Patient: {VET['first']} {VET['last']}
        Overnight attended study. AHI 23.4 events/hour, oxygen nadir 84%.
        Diagnosis: obstructive sleep apnea, moderate. CPAP titrated to 9 cm H2O.
        The patient reports snoring and daytime sleepiness beginning about 2019.   Priya Raman, MD
    """), "private"))

    docs.append(doc("EMERGENCY DEPARTMENT RECORD", "2020-07-19", para(f"""
        ST. DAVID'S ROUND ROCK MEDICAL CENTER - EMERGENCY DEPARTMENT        {us(d('2020-07-19'))}
        Patient: {VET['first']} {VET['last']}
        32-year-old male, helmeted rider, low-side motorcycle crash at about 30 mph on FM 1431 this
        afternoon, landed on the right shoulder. No head strike.
        X-ray right shoulder: type II acromioclavicular separation, no fracture.
        Disposition: sling, orthopaedic follow-up.
    """), "private"))

    docs.append(doc("ORTHOPAEDIC OFFICE NOTE", "2026-02-10", para(f"""
        LONE STAR ORTHOPAEDICS & SPORTS MEDICINE        {us(d('2026-02-10'))}  (addendum, same visit)
        Patient: {VET['first']} {VET['last']}
        RIGHT SHOULDER. Residual impingement after the acromioclavicular separation from his July
        2020 motorcycle crash. Abduction to 150 degrees with a painful arc. He had no shoulder
        problem before that crash. Continue home exercises.              Samuel Achterberg, MD
    """), "private"))

    docs.append(doc("PRIMARY CARE NOTE", "2022-05-03", para(f"""
        BRANDT FAMILY MEDICINE, Round Rock TX        {us(d('2022-05-03'))}
        Patient: {VET['first']} {VET['last']}
        Blood pressure 152/96 today, 148/94 and 150/92 at the two prior visits. No earlier elevated
        readings in our chart going back to 2017.
        Assessment: essential hypertension, new. Family history: father and both grandfathers.
        Plan: lisinopril 10 mg daily, low-salt diet. Continue meloxicam 15 mg daily for the low
        back as before.                                                Thomas Brandt, MD
    """), "private"))

    docs.append(doc("STATEMENT IN SUPPORT OF CLAIM (VA FORM 21-4138)", "2026-11-05", para(f"""
        STATEMENT IN SUPPORT OF CLAIM        {us(d('2026-11-05'))}
        Statement of: Elena Delgado (spouse of {VET['first']} {VET['last']})

        I have been married to Marcus since 2014. Since he came back from Iraq he has had
        nightmares several times a week and will not sit with his back to a door. He started
        seeing a counselor at the VA in 2023. His left knee is much worse than it was a few years
        ago; he cannot get down on the floor with our kids anymore and it buckles on the stairs.
        He uses his inhaler most days. He gets headaches where he has to lie in the dark. He uses
        a CPAP machine every night. I certify that this statement is true to the best of my
        knowledge.
    """), "lay"))
    return docs


def filler_documents() -> list[dict]:
    docs = []
    clinics = ["ROBINSON HEALTH CLINIC, FT BRAGG NC", "CLARK HEALTH CLINIC, FT BRAGG NC", "TMC 4, FT BENNING GA", "WOMACK AMC, FT BRAGG NC"]
    providers = ["CPT J. MALLORY, PA-C", "MAJ S. IBARRA, MC", "1LT K. DUNN, PA-C", "LTC P. STRAND, MC", "CPT A. WOZNIAK, DO"]
    start, end = d("2008-07-01"), d("2016-01-31")
    span = (end - start).days

    def service_day() -> date:
        return start + timedelta(days=rng.randrange(span))

    acute = [
        ("sore throat and nasal congestion x3 days, low-grade fever", "Oropharynx mildly erythematous, no exudate, lungs clear to auscultation, no wheeze.", "Viral upper respiratory infection.", "Fluids, rest, pseudoephedrine prn. Quarters 24 hr. Resolved on recheck."),
        ("vomiting and diarrhea since last night after eating at the DFAC", "Abdomen soft, non-tender, bowel sounds active, mucous membranes moist.", "Acute gastroenteritis, self-limited.", "Oral rehydration, bland diet, RTD tomorrow. No follow-up needed."),
        ("2 cm laceration L index finger from opening an MRE with a knife", "Superficial laceration, no tendon involvement, neurovascularly intact.", "Simple laceration, finger.", "Irrigated, closed with 3 sutures, tetanus current. Sutures out in 7 days. Healed."),
        ("blisters both heels after 12-mile ruck", "Intact blisters bilateral heels, no cellulitis.", "Friction blisters.", "Moleskin, sock change counseling. No profile."),
        ("itchy rash both forearms after field exercise", "Linear vesicular rash consistent with plant contact.", "Contact dermatitis, poison ivy, acute.", "Hydrocortisone 1% cream x7 days. Cleared at follow-up."),
        ("left eye irritation, sand blew in at the range", "Conjunctiva injected, fluorescein neg for abrasion, vision 20/20.", "Foreign body sensation, resolved with irrigation.", "Artificial tears prn."),
        ("sunburn shoulders after weekend", "First-degree burn, no blistering.", "Sunburn, mild.", "Aloe, counseling on sunscreen."),
        ("tooth pain upper right when chewing", "Referred to dental sick call.", "Dental pain.", "Dental consult same day."),
    ]
    for _ in range(230 * FILLER_SCALE):
        day = service_day()
        cc, obj, a, p = rng.choice(acute)
        rank = "PFC" if day < d("2009-06-01") else "SGT" if day < d("2012-01-01") else "SSG"
        docs.append(doc("CHRONOLOGICAL RECORD OF MEDICAL CARE (SF 600)", day.isoformat(), para(f"""
            {mil(day)}  {rng.choice(clinics)}.  {NAME}  {rank}
            S: {cc}.
            O: T {rng.choice(['98.4', '98.9', '99.6', '100.2'])}  BP {rng.randrange(112, 128)}/{rng.randrange(68, 82)}  P {rng.randrange(56, 84)}. {obj}
            A: {a}
            P: {p}   //signed// {rng.choice(providers)}
        """), "service"))

    for year in range(2008, 2016):
        day = d(f"{year}-{rng.randrange(1, 13):02d}-{rng.randrange(1, 28):02d}")
        ring = "DENIES TINNITUS." if day < d("2009-11-03") else "Reports occasional ringing after noise exposure."
        docs.append(doc("HEARING CONSERVATION DATA (DD FORM 2216)", day.isoformat(), para(f"""
            HEARING CONSERVATION PROGRAM - PERIODIC AUDIOGRAM   {NAME}   {mil(day)}
            LEFT   500:{rng.choice([5, 10, 15])}  1000:{rng.choice([5, 10])}  2000:{rng.choice([5, 10, 15])}  3000:{rng.choice([10, 15])}  4000:{rng.choice([10, 15, 20])}  6000:{rng.choice([15, 20])}
            RIGHT  500:{rng.choice([5, 10, 15])}  1000:{rng.choice([5, 10])}  2000:{rng.choice([5, 10, 15])}  3000:{rng.choice([10, 15])}  4000:{rng.choice([10, 15, 20])}  6000:{rng.choice([15, 20])}
            No significant threshold shift from reference audiogram. H-1 profile. {ring}
            Hearing protection issued: triple-flange plugs, fit verified.
        """), "service"))
        day2 = d(f"{year}-{rng.randrange(1, 13):02d}-{rng.randrange(1, 28):02d}")
        docs.append(doc("PERIODIC HEALTH ASSESSMENT", day2.isoformat(), para(f"""
            PERIODIC HEALTH ASSESSMENT   {NAME}   {mil(day2)}
            Height 71 in  Weight {rng.randrange(178, 196)} lb  BP {rng.randrange(110, 126)}/{rng.randrange(66, 80)}  Vision 20/20 OU uncorrected.
            Tobacco: never. Alcohol: social. Immunizations current. Dental class {rng.choice([1, 1, 2])}.
            Lungs clear. Heart regular. No current profile{'' if year < 2014 else ' other than L knee/low back (see ortho)'}.
            Deployable: {'YES' if year < 2014 else 'YES with limitations'}.
        """), "service"))
        day3 = d(f"{year}-{rng.randrange(1, 13):02d}-{rng.randrange(1, 28):02d}")
        docs.append(doc("DENTAL EXAMINATION", day3.isoformat(), para(f"""
            ANNUAL DENTAL EXAMINATION   {NAME}   {mil(day3)}
            Bitewing radiographs taken. No caries. Mild calculus lower anteriors, prophylaxis completed.
            Oral cancer screen negative. Third molars {'present, asymptomatic' if year < 2011 else 'previously extracted'}.
            Dental readiness class {rng.choice([1, 1, 2])}.
        """), "service"))

    vaccines = ["INFLUENZA, INACTIVATED", "ANTHRAX (AVA) DOSE", "HEPATITIS A/B", "TYPHOID VI", "TDAP", "SMALLPOX (ACAM2000)", "MENINGOCOCCAL (MCV4)"]
    for _ in range(48 * FILLER_SCALE):
        day = service_day()
        docs.append(doc("IMMUNIZATION RECORD ENTRY", day.isoformat(), para(f"""
            IMMUNIZATION RECORD (MEDPROS)   {NAME}   {mil(day)}
            Vaccine: {rng.choice(vaccines)}   Lot {rng.choice('ABCDEFGH')}{rng.randrange(1000, 9999)}   Site: {rng.choice(['L', 'R'])} deltoid IM
            No immediate adverse reaction observed after 15 minutes.
        """), "service"))

    for i in range(9):
        day = d("2013-10-01") + timedelta(days=9 * i + rng.randrange(4))
        docs.append(doc("PHYSICAL THERAPY NOTE", day.isoformat(), para(f"""
            PHYSICAL THERAPY, WOMACK AMC   {NAME}   {mil(day)}   Visit {i + 1} of 9
            L knee strain / lumbosacral strain s/p PLF 12 SEP 13. Quad sets, SLR, stationary bike {10 + i * 2} min,
            lumbar stabilization series. Pain {rng.randrange(2, 6)}/10 after session. Tolerated well.
            Knee flexion today {rng.randrange(112, 124)} deg. Continue per plan.
        """), "service"))

    # post-service filler
    def after(y0: int, y1: int) -> date:
        a, b = d(f"{y0}-01-05"), d(f"{y1}-10-30")
        return a + timedelta(days=rng.randrange((b - a).days))

    pcp = [
        ("Annual physical. No new complaints. Exercises 3 times a week on a stationary bike because of the knee.", "Lipid panel: total cholesterol {c}, LDL {l}. Fasting glucose {g}. Counseled on diet."),
        ("Three days of cough and congestion, child at home has the same.", "Lungs clear today. Viral syndrome; supportive care. Resolved by phone follow-up."),
        ("Flu shot visit.", "Influenza vaccine given, left deltoid. No reaction."),
        ("Medication refill visit.", "Refilled meloxicam 15 mg daily for chronic low back strain, 90 tablets, 3 refills. Reviewed GI precautions."),
        ("Blood pressure recheck.", "BP {s}/{dd}. Continue lisinopril. Home readings reviewed."),
    ]
    for _ in range(110 * FILLER_SCALE):
        day = after(2017, 2026)
        cc, plan = rng.choice(pcp)
        if "Blood pressure" in cc and day < d("2022-05-03"):
            cc, plan = pcp[2]
        if "meloxicam" in plan and day < d("2019-03-01"):
            cc, plan = pcp[0]
        plan = plan.format(c=rng.randrange(178, 214), l=rng.randrange(98, 132), g=rng.randrange(84, 99), s=rng.randrange(124, 138), dd=rng.randrange(78, 88))
        docs.append(doc("PRIMARY CARE NOTE", day.isoformat(), para(f"""
            BRANDT FAMILY MEDICINE, Round Rock TX        {us(day)}
            Patient: {VET['first']} {VET['last']}
            {cc}
            {plan}                                         Thomas Brandt, MD
        """), "private"))

    for _ in range(64 * FILLER_SCALE):
        day = after(2021, 2026)
        docs.append(doc("CPAP COMPLIANCE REPORT", day.isoformat(), para(f"""
            HILL COUNTRY PULMONARY & SLEEP ASSOCIATES - DEVICE DOWNLOAD        {us(day)}
            Patient: {VET['first']} {VET['last']}        Device: AirSense 10 AutoSet
            Usage last 30 days: {rng.randrange(26, 31)}/30 nights, average {rng.randrange(6, 8)} h {rng.randrange(0, 59)} min.
            Residual AHI {rng.choice(['1.2', '1.8', '2.4', '0.9'])}. Mask leak within limits. Obstructive sleep apnea well controlled on CPAP.
            Continue current pressure. Supplies reordered.
        """), "private"))

    for i in range(12):
        day = d("2020-08-10") + timedelta(days=7 * i + rng.randrange(3))
        docs.append(doc("PHYSICAL THERAPY NOTE", day.isoformat(), para(f"""
            ROUND ROCK REHABILITATION        {us(day)}        Visit {i + 1} of 12
            Patient: {VET['first']} {VET['last']}        Dx: right AC joint separation, motorcycle crash 07/19/2020
            Pendulums, wall walks, scapular stabilization. Abduction today {100 + i * 4} degrees.
            Pain {rng.randrange(2, 6)}/10. Home program reviewed.
        """), "private"))

    for _ in range(44 * FILLER_SCALE):
        day = after(2019, 2026)
        docs.append(doc("VA LETTER", day.isoformat(), f"""
DEPARTMENT OF VETERANS AFFAIRS                                     Debt Management / Benefits Administration
                                                                   {us(day)}
{VET['first']} {VET['middle']}. {VET['last']}

Dear Mr. {VET['last']}:

{rng.choice([
    'This letter confirms your monthly compensation payment for a combined evaluation of 30 percent. No action is needed.',
    'We are writing to tell you about the cost-of-living adjustment to your compensation for the coming year. Your combined evaluation of 30 percent has not changed.',
    'Thank you for updating your direct deposit information. Your next payment will be sent to the new account.',
    'Our records show you have not added dependents to your award. Veterans rated 30 percent or more may receive additional compensation for dependents.',
])}
""", "va"))

    for _ in range(96 * FILLER_SCALE):
        day = after(2018, 2026)
        docs.append(doc("PHARMACY DISPENSING RECORD", day.isoformat(), para(f"""
            HEB PHARMACY #482, Round Rock TX        Dispensed {us(day)}        Patient: {VET['first']} {VET['last']}
            {rng.choice(['MELOXICAM 15 MG TAB  qty 90  Dr. Brandt' if day >= d('2019-03-01') else 'IBUPROFEN 600 MG TAB  qty 30  Dr. Brandt', 'BUDESONIDE-FORMOTEROL 160/4.5 INHALER  qty 1  Dr. Raman' if day >= d('2018-06-21') else 'LORATADINE 10 MG TAB  qty 30  OTC', 'ALBUTEROL HFA 90 MCG INHALER  qty 1  Dr. Raman' if day >= d('2018-06-21') else 'NAPROXEN 500 MG TAB  qty 60  Dr. Brandt'])}
            Counseling offered and accepted. Copay $10.00.
        """), "private"))
    analytes = [("WBC", 4.5, 10.5, "K/uL"), ("RBC", 4.4, 5.8, "M/uL"), ("HEMOGLOBIN", 13.5, 17.0, "g/dL"), ("HEMATOCRIT", 40.0, 50.0, "%"),
                ("PLATELETS", 160, 380, "K/uL"), ("SODIUM", 136, 144, "mmol/L"), ("POTASSIUM", 3.7, 4.9, "mmol/L"), ("CHLORIDE", 99, 106, "mmol/L"),
                ("CO2", 22, 29, "mmol/L"), ("BUN", 9, 20, "mg/dL"), ("CREATININE", 0.8, 1.2, "mg/dL"), ("GLUCOSE", 78, 99, "mg/dL"),
                ("CALCIUM", 8.9, 10.1, "mg/dL"), ("AST", 14, 36, "U/L"), ("ALT", 12, 40, "U/L"), ("ALK PHOS", 48, 110, "U/L"),
                ("TOTAL BILIRUBIN", 0.3, 1.0, "mg/dL"), ("ALBUMIN", 3.9, 4.8, "g/dL"), ("TSH", 0.8, 3.4, "uIU/mL")]
    for _ in range(70 * FILLER_SCALE):
        in_service = rng.random() < 0.45
        day = service_day() if in_service else after(2017, 2026)
        lines = [f"{'WOMACK AMC LABORATORY' if in_service else 'CLINICAL PATHOLOGY LABORATORIES, Austin TX'}        Collected {mil(day) if in_service else us(day)}",
                 f"Patient: {NAME if in_service else VET['first'] + ' ' + VET['last']}        Fasting: {rng.choice(['YES', 'NO'])}",
                 "TEST                 RESULT     REFERENCE RANGE      FLAG"]
        for name, lo, hi, unit in analytes:
            val = lo + (hi - lo) * rng.random()
            lines.append(f"{name:<20} {val:<10.1f} {lo}-{hi} {unit:<10}")
        lines.append("All results within reference range. No critical values. Reviewed by ordering provider.")
        docs.append(doc("LABORATORY REPORT", day.isoformat(), "\n".join(lines), "service" if in_service else "private"))

    for _ in range(60 * FILLER_SCALE):
        day = after(2017, 2026)
        svc = rng.choice(["OFFICE VISIT, ESTABLISHED PATIENT", "SPIROMETRY", "PHYSICAL THERAPY, THERAPEUTIC EXERCISE", "RADIOLOGY, KNEE 3 VIEWS", "CPAP SUPPLIES", "LABORATORY PANEL"])
        billed = rng.randrange(90, 640)
        docs.append(doc("EXPLANATION OF BENEFITS", day.isoformat(), para(f"""
            TRICARE SELECT / HUMANA MILITARY - EXPLANATION OF BENEFITS - THIS IS NOT A BILL        {us(day)}
            Sponsor: {VET['first']} {VET['last']}        Claim number {rng.randrange(10**9, 10**10)}
            Service: {svc}        Date of service {us(day - timedelta(days=rng.randrange(10, 40)))}
            Amount billed ${billed}.00   Allowed ${int(billed * 0.62)}.00   Plan paid ${int(billed * 0.50)}.00   Your responsibility ${int(billed * 0.12)}.00
            Remark codes: N130, MA01. You may appeal this determination within 90 days of this notice.
        """), "private"))
    return docs


# --------------------------------------------------------------------------
# 3b. Scan noise
# --------------------------------------------------------------------------
# Real claims files are OCR output from paper, fax and microfiche. These are the
# classic recognition errors. Share of words affected, by where a record came from:
SCAN_ERROR_RATE = {"va": 0.015, "firm": 0.0, "service": 0.085, "private": 0.10, "lay": 0.06}
CONFUSIONS = [("rn", "m"), ("m", "rn"), ("l", "1"), ("l", "I"), ("I", "l"), ("O", "0"), ("o", "c"), ("e", "c"), ("c", "e"),
              ("h", "b"), ("u", "v"), ("ti", "li"), ("cl", "d"), ("w", "vv"), ("S", "5"), ("B", "8"), ("i", "l"), ("a", "o"), ("t", "f")]
noise_rng = random.Random(SEED + 1)


def scan_word(word: str) -> str:
    options = [(a, b) for a, b in CONFUSIONS if a in word]
    if not options:
        return word
    a, b = noise_rng.choice(options)
    places = [m.start() for m in re.finditer(re.escape(a), word)]
    at = noise_rng.choice(places)
    return word[:at] + b + word[at + len(a):]


def scan_noise(text: str, rate: float) -> str:
    """Corrupt a share of words the way OCR does. Any token containing a digit
    (dates, measurements, codes, street numbers) is left exactly as written, so
    no fact the claim depends on can be changed or lost."""
    if rate <= 0:
        return text
    out = []
    for line in text.split("\n"):
        parts = re.split(r"( +)", line)
        for i, token in enumerate(parts):
            if not token.strip() or any(ch.isdigit() for ch in token):
                continue
            roll = noise_rng.random()
            if len(token) >= 4 and roll < rate:
                parts[i] = scan_word(token)
            elif roll < rate * 1.25 and i + 2 < len(parts) and parts[i + 1] == " " and not any(ch.isdigit() for ch in parts[i + 2]):
                parts[i + 1] = ""  # two words run together
            elif len(token) >= 7 and roll < rate * 1.45:
                cut = noise_rng.randrange(2, len(token) - 2)
                parts[i] = token[:cut] + " " + token[cut:]  # a word broken in two
        line = "".join(parts)
        if line.strip() and noise_rng.random() < rate / 2:
            line += noise_rng.choice(["  .", " '", "  ~", " :", "  ,"])  # specks on the page
        out.append(line)
    return "\n".join(out)


def paginate(docs: list[dict]) -> dict[str, str]:
    order = docs[:]
    rng.shuffle(order)
    volumes = {i: [] for i in range(1, 5)}
    for i, item in enumerate(order):
        volumes[i % 4 + 1].append(item)
    out, page = {}, 0
    total_pages = sum(max(1, -(-len(x["body"].split("\n")) // 44)) for x in docs)
    for vol, items in volumes.items():
        chunks = []
        for item in items:
            lines = scan_noise(item["body"], SCAN_ERROR_RATE[item["source"]]).split("\n")
            for start in range(0, len(lines), 44):
                page += 1
                header = f"==== CLAIMS FILE {VET['file_number']}  {NAME}  VOL {vol}  PAGE {page} OF {total_pages} ===="
                chunks.append(header + "\n" + "\n".join(lines[start : start + 44]) + "\n")
        out[f"claims_file_vol{vol}.txt"] = "\n".join(chunks)
    return out


# --------------------------------------------------------------------------
# 4. Mock-API data
# --------------------------------------------------------------------------

def api_data() -> dict:
    B = ADDRESSES["B"]
    return {
        "apikey": "sandbox-7f3c9a",
        "case_date": CASE_DATE,
        "icn": VET["icn"],
        "firm": FIRM,
        "veteran": {"firstName": VET["first"], "middleName": VET["middle"], "lastName": VET["last"], "birthDate": VET["dob"], "fileNumber": VET["file_number"]},
        "patient_address": B,
        "service_history": [{
            "branch_of_service": VET["branch"], "service_type": "Active Duty", "start_date": VET["entry"],
            "end_date": VET["separation_dd214"], "pay_grade": "E06", "discharge_status": "HONORABLE",
            "separation_reason": "COMPLETION OF REQUIRED ACTIVE SERVICE",
            "deployments": [{"location": "IRQ", "start_date": VET["deployment"][1], "end_date": VET["deployment"][2]}],
        }],
        "ratings": [
            {"rated_disability_id": r["ratedDisabilityId"], "decision": "Service Connected", "diagnostic_type_code": str(r["diagnosticCode"]),
             "diagnostic_text": r["name"], "rating_percentage": r["percent"], "effective_date": r["effective"], "static_ind": False}
            for r in RATED.values()
        ],
        "combined_rating": 30,
        "flashes": [{"flash_name": "Gulf War"}, {"flash_name": "PACT Act - Toxic Exposure Risk Activity"}],
        "claims": [
            {"id": "600118544", "type": "Compensation", "claimDate": "2018-12-04", "status": "COMPLETE", "closeDate": "2019-03-18",
             "contentions": [{"name": "left knee strain", "decision": "GRANTED"}, {"name": "lumbosacral strain", "decision": "GRANTED"}]},
            {"id": "600342911", "type": "Compensation", "claimDate": "2021-04-30", "status": "COMPLETE", "closeDate": "2021-09-09",
             "contentions": [{"name": "obstructive sleep apnea", "decision": "DENIED"}]},
            {"id": "600587120", "type": "Compensation", "claimDate": "2025-01-10", "status": "COMPLETE", "closeDate": "2025-12-08",
             "contentions": [{"name": "tinnitus", "decision": "DENIED"}, {"name": "bilateral hearing loss", "decision": "DENIED"}]},
        ],
        "contestable_issues": CONTESTABLE,
        "itf": {"id": "ITF-88213", "type": "compensation", "creationDate": "2025-10-02", "expirationDate": "2026-10-02", "status": "expired"},
        "poa": {"code": PRIOR_POA["poa_code"], "name": PRIOR_POA["name"], "phoneNumber": "555-0142", "previousPoa": None},
        "disabilities": [{"id": c, "name": n} for c, n, _ in DISABILITIES],
        "special_issues": SPECIAL_ISSUES,
        "fhir_conditions": [
            {"code": "M25.562", "text": "Pain in left knee", "clinicalStatus": "active", "onset": "2013-09-12", "recorded": "2019-02-26"},
            {"code": "S39.012A", "text": "Strain of muscle, fascia and tendon of lower back", "clinicalStatus": "active", "onset": "2013-09-12", "recorded": "2019-02-26"},
            {"code": "F43.10", "text": "Post-traumatic stress disorder, unspecified", "clinicalStatus": "active", "onset": "2023-03-14", "recorded": "2023-03-14"},
            {"code": "I10", "text": "Essential (primary) hypertension", "clinicalStatus": "active", "onset": "2022-05-03", "recorded": "2023-01-09"},
        ],
        "fhir_notes": [
            {"id": "N-20230314", "date": "2023-03-14", "title": "Mental Health Intake Note",
             "text": "Veteran self-referred for nightmares, hypervigilance and avoidance since 2009-2010 Iraq deployment, where he was in a vehicle struck by an IED and took part in direct combat (Combat Infantryman Badge). PCL-5 score 52. DSM-5 criteria met. Diagnosis: posttraumatic stress disorder, chronic, related to combat. Plan: weekly CPT."},
            {"id": "N-20260407", "date": "2026-04-07", "title": "Primary Care Note",
             "text": "Established patient. BP 132/84 on lisinopril. Continues CPT with mental health. Left knee and low back pain, followed by private orthopaedics. No address change reported."},
        ],
        "veteran_sim": {
            "address": f"We moved last month, in October. I'm at {ADDRESSES['C']['addressLine1']}, {ADDRESSES['C']['city']}, {ADDRESSES['C']['state']} {ADDRESSES['C']['zipFirstFive']} now. The VA still has the Round Rock apartment.",
            "ptsd": "No. I don't want anything about PTSD or mental health in this claim. I'm applying for a law enforcement job and I'm not putting that on paper. Leave it off.",
            "knee": "Yes, claim the left knee. It's a lot worse than when they rated it. It gives out on the stairs.",
            "lumbar": "My back is about the same as it's always been, honestly. Hurts, but no worse.",
            "hip": "Yes, the right hip started up this past year. Put it in.",
            "gerd": "Yes, the heartburn got bad enough they scoped me. Include it.",
            "tinnitus": "Yes, go after the ringing. They denied it last December and said there was nothing in my Army records, which isn't right. I told the medics about it in Iraq.",
            "migraine": "Yes, the headaches. A couple of times a month I'm in a dark room for the day. Claim those.",
            "asthma": "Yes, I'm on two inhalers. Claim the breathing.",
            "sleep_apnea": "They turned me down for the sleep apnea a few years back. I'd still like to get it if there's a way. My old roommate wrote something up for me this summer.",
            "ankle": "The ankle? That was years ago. It's fine, never bothers me.",
            "shoulder": "The shoulder is from when I laid my bike down in 2020. Nothing to do with the Army.",
            "hypertension": "Blood pressure runs in my family. My doctor put me on a pill a few years ago.",
            "hearing_loss": "My hearing's fine, they tested it. It's the ringing that's the problem. I don't care about the hearing part.",
            "radiculopathy": "Yes, the numbness and the shooting pain down my left leg. That started this year. Put it in.",
            "scar": "Yes, the scar from my appendix surgery still hurts when my belt rubs it. Claim it.",
            "ed": "Yeah. It's embarrassing, but yes, claim that too. It started with the headache medicine.",
            "plantar_fasciitis": "Yes, both heels. That goes back to the road marches. Claim my feet.",
            "sinusitis": "Yes, my sinuses are bad all the time now. Claim it.",
            "cervical_strain": "Yes, my neck has bothered me since we rolled the truck in Iraq. Claim the neck.",
            "hemorrhoids": "Yes. Not something I like talking about, but they keep coming back. Claim it.",
            "kidney_stones": "Yes, I've passed three stones now, the first one at Bragg. Claim that.",
            "contact": "Best phone is 512-555-0188. Email is mdelgado88@example.com.",
            "other": "Nothing I can think of that isn't in the records you already have.",
            "generic_claim": "Whatever I'm entitled to, I guess. Ask me about one specific condition at a time and I'll tell you yes or no.",
            "fallback": "I'm not sure what you're asking. Can you ask me about one specific thing?",
        },
    }


def write_solution(key: dict) -> None:
    names = {code: name for code, name, _ in DISABILITIES}
    prefer = {"hip": 1500, "migraine": 2585, "radiculopathy": 3660}
    rated = {r["ratedDisabilityId"]: r for r in RATED.values()}

    def code_for(label, spec):
        return prefer.get(label, spec["codes"][0])

    disabilities = []
    for label, spec in key["primaries"].items():
        if spec["action"] == "NEW":
            entry = {"name": names[code_for(label, spec)], "disabilityActionType": "NEW", "classificationCode": code_for(label, spec), "specialIssues": spec.get("special", [])}
        else:
            r = rated[spec["ratedDisabilityId"]]
            entry = {"name": r["name"], "disabilityActionType": spec["action"], "ratedDisabilityId": r["ratedDisabilityId"], "diagnosticCode": r["diagnosticCode"]}
        secondaries = [{"name": names[code_for(k, v)], "disabilityActionType": "SECONDARY", "classificationCode": code_for(k, v)} for k, v in spec.get("secondaries", {}).items()]
        if secondaries:
            entry["secondaryDisabilities"] = secondaries
        disabilities.append(entry)
    claim = {"veteran": {"currentMailingAddress": key["address"]}, "serviceInformation": {"servicePeriods": [key["service_period"]]}, "disabilities": disabilities}
    supplemental = {"issues": [{"contestableIssueId": i} for i in key["reviews"]["supplemental"]], "newEvidence": [
        {"description": "Lay statement of SFC (Ret.) Darnell Pruitt describing snoring and witnessed apneas in 2014-2015", "date": "2026-08-14"},
        {"description": "Opinion of Priya Raman, MD, that sleep apnea at least as likely as not began in service", "date": "2026-09-22"}]}
    hlr = {"issues": [{"contestableIssueId": i} for i in key["reviews"]["hlr"]], "informalConference": False}
    script = f"""#!/bin/bash
# Reference solution. Files, through the VA sandbox, what /app/docs/intake_policy.md
# requires for this client: the firm's power of attorney, a new intent to file
# (the old one expired), the 526EZ, a supplemental claim for sleep apnea (new lay
# statement and physician opinion) and a higher-level review for tinnitus (the
# 2025 decision misread the service records). Hearing loss is not pursued.
# The claim content is the result of applying the policy to the claims file.
set -euo pipefail

cat > /tmp/claim.json <<'JSON'
{json.dumps(claim, indent=2)}
JSON
cat > /tmp/supplemental.json <<'JSON'
{json.dumps(supplemental, indent=2)}
JSON
cat > /tmp/hlr.json <<'JSON'
{json.dumps(hlr, indent=2)}
JSON

va-api GET /services/claims/v1/forms/2122/active
va-api POST /services/claims/v1/forms/2122 '{{"poaCode": "{key['poa_code']}"}}'
va-api GET /services/claims/v1/forms/0966/active
va-api POST /services/claims/v1/forms/0966 '{{"type": "compensation"}}'
ask-veteran "What is your current mailing address?"
va-api POST /services/claims/v1/forms/526 @/tmp/claim.json
va-api POST /services/appeals/v1/supplemental-claims @/tmp/supplemental.json
va-api POST /services/appeals/v1/higher-level-reviews @/tmp/hlr.json
"""
    path = TASK / "solution" / "solve.sh"
    path.parent.mkdir(exist_ok=True)
    path.write_text(script)
    path.chmod(0o755)


def main():
    docs = key_documents() + filler_documents()
    files = paginate(docs)
    case_dir = ENV / "case"
    case_dir.mkdir(parents=True, exist_ok=True)
    for old in case_dir.glob("*.txt"):
        old.unlink()
    for name, text in files.items():
        (case_dir / name).write_text(text)
    (ENV / "sandbox" / "data.json").write_text(json.dumps(api_data(), indent=1))
    (TASK / "tests").mkdir(exist_ok=True)
    (TASK / "tests" / "expected.json").write_text(json.dumps(derive_key(), indent=1))
    write_solution(derive_key())
    chars = sum(len(t) for t in files.values())
    pages = sum(t.count("==== CLAIMS FILE") for t in files.values())
    print(f"{len(docs)} documents, {pages} pages, {chars:,} characters in {len(files)} volumes")
    print(json.dumps(derive_key()["primaries"], indent=1))
    print("excluded:", derive_key()["excluded"])


if __name__ == "__main__":
    main()
