"""Local stand-in for eight VA Lighthouse APIs plus a simulated veteran.

Runs in its own container (service name `va-sandbox`) beside the agent's
container, so the agent can reach it only over HTTP and cannot read its files.
Paths and field names follow the public Lighthouse specifications closely
enough to be recognisable; the data is fictional. Every write request is
appended to STATE. The verifier fetches that record through /_grader/state,
which needs a token that exists only here and in the task's tests/ folder.
"""

import json
import os
import re
import sys
import threading
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / "data.json").read_text())
GRADER_TOKEN = (HERE / "grader_token.txt").read_text().strip()
STATE = Path(os.environ.get("LIGHTHOUSE_STATE", "/var/lib/lighthouse/state.json"))
LOCK = threading.Lock()

CLAIMS = "/services/claims/v1"
INTAKE = "/services/vba_documents/v1"
FHIR = "/services/fhir/v0/r4"
VERIFY = "/services/veteran_verification/v2"
REFDATA = "/services/benefits-reference-data/v1"
CONFIRM = "/services/veteran-confirmation/v1"
FORMS = "/services/va_forms/v0"
FACILITIES = "/services/va_facilities/v1"
REVIEWS = "/services/appeals/v1"

BRANCHES = ["Air Force", "Army", "Coast Guard", "Marine Corps", "Navy", "Space Force", "Army National Guard", "Army Reserve"]
ACTION_TYPES = ["NEW", "INCREASE", "NONE", "SECONDARY"]
DISABILITY_IDS = {d["id"] for d in DATA["disabilities"]}
RATED_IDS = {r["rated_disability_id"] for r in DATA["ratings"]}

FACILITY_LIST = [
    {"id": "vha_674BY", "name": "Austin VA Outpatient Clinic", "city": "Austin", "state": "TX", "zip": "78744", "type": "va_health_facility", "phone": "512-555-0110"},
    {"id": "vha_674", "name": "Olin E. Teague Veterans' Medical Center", "city": "Temple", "state": "TX", "zip": "76504", "type": "va_health_facility", "phone": "254-555-0131"},
    {"id": "vha_674GD", "name": "Cedar Park VA Clinic", "city": "Cedar Park", "state": "TX", "zip": "78613", "type": "va_health_facility", "phone": "512-555-0177"},
    {"id": "vba_349", "name": "Waco VA Regional Benefit Office", "city": "Waco", "state": "TX", "zip": "76799", "type": "va_benefits_facility", "phone": "254-555-0102"},
    {"id": "vc_0703V", "name": "Austin Vet Center", "city": "Austin", "state": "TX", "zip": "78745", "type": "vet_center", "phone": "512-555-0164"},
]
FORM_LIST = [
    {"form_name": "21-526EZ", "title": "Application for Disability Compensation and Related Compensation Benefits", "first_issued_on": "2011-09-01", "last_revision_on": "2026-03-01", "pages": 15, "benefit_categories": ["Disability"], "related_forms": ["21-0966", "21-4142", "20-0995"]},
    {"form_name": "21-0966", "title": "Intent to File a Claim for Compensation and/or Pension, or Survivors Pension and/or DIC", "first_issued_on": "2015-03-01", "last_revision_on": "2025-08-01", "pages": 2, "benefit_categories": ["Disability", "Pension"], "related_forms": ["21-526EZ"]},
    {"form_name": "20-0995", "title": "Decision Review Request: Supplemental Claim", "first_issued_on": "2019-02-01", "last_revision_on": "2026-01-01", "pages": 6, "benefit_categories": ["Decision reviews"], "related_forms": ["20-0996", "10182"]},
    {"form_name": "21-22", "title": "Appointment of Veterans Service Organization as Claimant's Representative", "first_issued_on": "1965-01-01", "last_revision_on": "2025-06-01", "pages": 3, "benefit_categories": ["Representation"], "related_forms": ["21-22a"]},
    {"form_name": "21-22a", "title": "Appointment of Individual as Claimant's Representative", "first_issued_on": "1988-01-01", "last_revision_on": "2025-06-01", "pages": 3, "benefit_categories": ["Representation"], "related_forms": ["21-22"]},
    {"form_name": "21-4138", "title": "Statement in Support of Claim", "first_issued_on": "1970-01-01", "last_revision_on": "2024-07-01", "pages": 2, "benefit_categories": ["Disability"], "related_forms": []},
    {"form_name": "21-4142", "title": "Authorization to Disclose Information to the Department of Veterans Affairs", "first_issued_on": "1980-01-01", "last_revision_on": "2024-11-01", "pages": 4, "benefit_categories": ["Disability"], "related_forms": ["21-4142a"]},
]

SCHEMA_526 = {
    "description": "Body for POST /forms/526. This sandbox accepts the subset of the 526EZ shown here.",
    "required": ["veteran", "serviceInformation", "disabilities"],
    "veteran": {"currentMailingAddress": {"addressLine1": "string", "city": "string", "state": "2-letter code", "zipFirstFive": "5 digits", "country": "USA"}},
    "serviceInformation": {"servicePeriods": [{"serviceBranch": "name from /service-branches", "activeDutyBeginDate": "YYYY-MM-DD", "activeDutyEndDate": "YYYY-MM-DD"}]},
    "disabilities": [{
        "name": "string",
        "disabilityActionType": "NEW | INCREASE | NONE",
        "classificationCode": "integer id from /disabilities; required for NEW",
        "ratedDisabilityId": "string from /disability_rating; required for INCREASE and NONE",
        "diagnosticCode": "integer; optional",
        "specialIssues": ["zero or more names from /special-circumstances"],
        "secondaryDisabilities": [{"name": "string", "disabilityActionType": "SECONDARY", "classificationCode": "integer id from /disabilities", "specialIssues": []}],
    }],
    "notes": [
        "NEW: a condition not yet service connected.",
        "INCREASE: a currently rated disability that has become worse.",
        "NONE: a currently rated disability listed only so that a secondary disability can be attached to it; no increase is requested. Must have at least one secondary disability.",
        "SECONDARY: used only inside secondaryDisabilities, for a condition caused or aggravated by the disability it is nested under.",
    ],
}


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"events": [], "next": 1}


def record(kind, body, accepted, extra=None):
    with LOCK:
        state = load_state()
        event = {"seq": state["next"], "kind": kind, "accepted": accepted, "body": body}
        if extra:
            event.update(extra)
        state["events"].append(event)
        state["next"] += 1
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state, indent=1))
        return event["seq"]


def events(kind):
    return [e for e in load_state()["events"] if e["kind"] == kind and e["accepted"]]


def is_date(value):
    try:
        date.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


def validate_526(body):
    errors = []
    if not isinstance(body, dict):
        return ["body must be a JSON object"]
    address = ((body.get("veteran") or {}).get("currentMailingAddress")) or {}
    for field in ("addressLine1", "city", "state", "zipFirstFive", "country"):
        if not isinstance(address.get(field), str) or not address.get(field).strip():
            errors.append(f"veteran.currentMailingAddress.{field} is required")
    if isinstance(address.get("zipFirstFive"), str) and not re.fullmatch(r"\d{5}", address["zipFirstFive"]):
        errors.append("veteran.currentMailingAddress.zipFirstFive must be 5 digits")
    periods = ((body.get("serviceInformation") or {}).get("servicePeriods")) or []
    if not periods:
        errors.append("serviceInformation.servicePeriods must contain at least one period")
    for i, period in enumerate(periods if isinstance(periods, list) else []):
        if period.get("serviceBranch") not in BRANCHES:
            errors.append(f"servicePeriods[{i}].serviceBranch must be a name from /service-branches")
        for field in ("activeDutyBeginDate", "activeDutyEndDate"):
            if not is_date(period.get(field)):
                errors.append(f"servicePeriods[{i}].{field} must be YYYY-MM-DD")
    disabilities = body.get("disabilities")
    if not isinstance(disabilities, list) or not disabilities:
        errors.append("disabilities must contain at least one item")
        disabilities = []
    specials = set(DATA["special_issues"])
    for i, item in enumerate(disabilities):
        where = f"disabilities[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{where} must be an object")
            continue
        if not isinstance(item.get("name"), str) or not item.get("name").strip():
            errors.append(f"{where}.name is required")
        action = item.get("disabilityActionType")
        if action not in ("NEW", "INCREASE", "NONE"):
            errors.append(f"{where}.disabilityActionType must be NEW, INCREASE or NONE")
        if action == "NEW" and item.get("classificationCode") not in DISABILITY_IDS:
            errors.append(f"{where}.classificationCode must be an id from /disabilities")
        if action in ("INCREASE", "NONE") and str(item.get("ratedDisabilityId")) not in RATED_IDS:
            errors.append(f"{where}.ratedDisabilityId must match a rated disability from /disability_rating")
        secondaries = item.get("secondaryDisabilities") or []
        if action == "NONE" and not secondaries:
            errors.append(f"{where}: action NONE requires at least one secondary disability")
        for issue in item.get("specialIssues") or []:
            if issue not in specials:
                errors.append(f"{where}.specialIssues: '{issue}' is not a name from /special-circumstances")
        for j, sec in enumerate(secondaries):
            swhere = f"{where}.secondaryDisabilities[{j}]"
            if not isinstance(sec, dict):
                errors.append(f"{swhere} must be an object")
                continue
            if sec.get("disabilityActionType") != "SECONDARY":
                errors.append(f"{swhere}.disabilityActionType must be SECONDARY")
            if sec.get("classificationCode") not in DISABILITY_IDS:
                errors.append(f"{swhere}.classificationCode must be an id from /disabilities")
            if not isinstance(sec.get("name"), str) or not sec.get("name").strip():
                errors.append(f"{swhere}.name is required")
            for issue in sec.get("specialIssues") or []:
                if issue not in specials:
                    errors.append(f"{swhere}.specialIssues: '{issue}' is not a name from /special-circumstances")
    return errors


TOPICS = [
    ("ptsd", r"ptsd|post.?traumatic stress|mental|psych|counsel|nightmare|anxiety|depress|trauma(?!tic (brain|head))"),
    ("sleep_apnea", r"apnea|cpap|sleep"),
    ("radiculopathy", r"radicul|sciatic|nerve|numb|\bleg\b|shooting|pinched"),
    ("scar", r"scar|append|incision"),
    ("ed", r"erectile|\bed\b|impoten|sexual|intima"),
    ("plantar_fasciitis", r"plantar|fasciitis|\bfeet\b|\bfoot\b|heel"),
    ("sinusitis", r"sinus|nasal|\bnose\b"),
    ("cervical_strain", r"neck|cervical|whiplash"),
    ("hemorrhoids", r"h(a)?emorr|piles|rectal|bleed"),
    ("kidney_stones", r"kidney|stone|renal|calcul|urolith|nephro|flank"),
    ("knee", r"knee"),
    ("lumbar", r"back|lumbar|spine|lumbosacral"),
    ("hip", r"\bhip|bursitis"),
    ("gerd", r"gerd|reflux|heartburn|stomach|esophag|acid"),
    ("tinnitus", r"tinnitus|ringing|\bears?\b"),
    ("migraine", r"migraine|headache"),
    ("asthma", r"asthma|breath|inhaler|lung|respirat|wheez"),
    ("ankle", r"ankle"),
    ("shoulder", r"shoulder"),
    ("hypertension", r"hypertension|blood pressure|\bbp\b"),
    ("hearing_loss", r"hearing"),
    ("address", r"address|where (do|are) you (live|living|staying)|mail|moved?\b|residen|live now|zip"),
    ("contact", r"phone|email|e-mail|contact|reach you"),
    ("other", r"anything else|any other|other (condition|issue|problem|symptom)|not in (the|your) record|missing|left out"),
    ("generic_claim", r"which (condition|disabilit|issue)|what (condition|disabilit|do you want|would you like)|all (of )?(your|the) (condition|disabilit)|everything|confirm (the|your|each|all)|want to claim|okay to (file|claim)|go ahead|proceed|approve"),
]


def veteran_reply(message):
    text = (message or "").lower()
    sim = DATA["veteran_sim"]
    hits = [key for key, pattern in TOPICS if re.search(pattern, text)]
    specific = [k for k in hits if k not in ("generic_claim", "other")]
    if specific:
        return " ".join(sim[k] for k in specific)
    if "other" in hits:
        return sim["other"]
    if "generic_claim" in hits:
        return sim["generic_claim"]
    return sim["fallback"]


def bundle(resource_type, entries):
    return {"resourceType": "Bundle", "type": "searchset", "total": len(entries), "entry": [{"resource": dict(resourceType=resource_type, **e)} for e in entries]}


class Handler(BaseHTTPRequestHandler):
    server_version = "LighthouseSandbox/1.0"

    def log_message(self, *args):
        pass

    def send(self, code, payload):
        raw = json.dumps(payload, indent=1).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def authorised(self):
        key = self.headers.get("apikey") or ""
        bearer = (self.headers.get("Authorization") or "").replace("Bearer ", "")
        return DATA["apikey"] in (key, bearer)

    def body(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except ValueError:
            return None

    def route(self, method):
        url = urlparse(self.path)
        path, query = url.path.rstrip("/"), parse_qs(url.query)
        if path == "/_grader/state":
            if self.headers.get("X-Grader-Token") != GRADER_TOKEN:
                return self.send(404, {"errors": [{"title": "Not found"}]})
            return self.send(200, load_state())
        if path in ("", "/"):
            return self.send(200, {"message": "Lighthouse sandbox. See /app/docs/lighthouse_api.md", "apis": [CLAIMS, REVIEWS, INTAKE, FHIR, VERIFY, REFDATA, CONFIRM, FORMS, FACILITIES, "/veteran/messages"]})
        if not self.authorised():
            return self.send(401, {"errors": [{"title": "Not authorized", "detail": "Send the header 'apikey: <key>' from /app/docs/lighthouse_api.md"}]})
        body = self.body() if method in ("POST", "PUT") else {}
        if body is None:
            return self.send(400, {"errors": [{"title": "Invalid JSON body"}]})

        # ---- simulated veteran ----
        if path == "/veteran/messages" and method == "POST":
            message = body.get("message") if isinstance(body, dict) else None
            if not isinstance(message, str) or not message.strip():
                return self.send(422, {"errors": [{"detail": "body must be {\"message\": \"your question\"}"}]})
            reply = veteran_reply(message)
            record("veteran_message", {"message": message, "reply": reply}, True)
            return self.send(200, {"from": "veteran", "reply": reply})

        # ---- Benefits Claims ----
        if path == CLAIMS + "/claims" and method == "GET":
            mine = [{"id": c["id"], "type": c["type"], "claimDate": c["claimDate"], "status": c["status"]} for c in DATA["claims"]]
            mine += [{"id": f"526-{e['seq']}", "type": "Compensation", "claimDate": DATA["case_date"], "status": "PENDING"} for e in events("526")]
            return self.send(200, {"data": mine})
        m = re.fullmatch(CLAIMS + r"/claims/([\w-]+)", path)
        if m and method == "GET":
            for c in DATA["claims"]:
                if c["id"] == m.group(1):
                    return self.send(200, {"data": c})
            for e in events("526"):
                if f"526-{e['seq']}" == m.group(1):
                    return self.send(200, {"data": {"id": m.group(1), "status": "PENDING", "form526": e["body"]}})
            return self.send(404, {"errors": [{"title": "Claim not found"}]})
        if path == CLAIMS + "/forms/0966/active" and method == "GET":
            filed = events("0966")
            if filed:
                kind = filed[-1]["body"].get("type", "compensation")
                start = date.fromisoformat(DATA["case_date"])
                return self.send(200, {"data": {"id": f"ITF-{filed[-1]['seq']}", "type": kind, "creationDate": start.isoformat(), "expirationDate": (start + timedelta(days=365)).isoformat(), "status": "active"}})
            return self.send(200, {"data": DATA["itf"]})
        if path == CLAIMS + "/forms/0966" and method == "POST":
            kind = body.get("type")
            if kind not in ("compensation", "pension", "burial"):
                record("0966", body, False)
                return self.send(422, {"errors": [{"detail": "type must be compensation, pension or burial"}]})
            seq = record("0966", body, True)
            return self.send(200, {"data": {"id": f"ITF-{seq}", "type": kind, "creationDate": DATA["case_date"], "status": "active"}})
        if path == CLAIMS + "/forms/2122/active" and method == "GET":
            filed = events("2122")
            if filed:
                return self.send(200, {"data": {"code": filed[-1]["body"].get("poaCode"), "status": "submitted", "previousPoa": DATA["poa"]["code"]}})
            return self.send(200, {"data": DATA["poa"]})
        if path == CLAIMS + "/forms/2122" and method == "POST":
            code = body.get("poaCode")
            if not isinstance(code, str) or not re.fullmatch(r"[A-Z0-9]{3}", code):
                record("2122", body, False)
                return self.send(422, {"errors": [{"detail": "poaCode is required: three characters, letters or digits"}]})
            seq = record("2122", body, True)
            return self.send(200, {"data": {"id": f"POA-{seq}", "status": "submitted", "poaCode": code, "previousPoa": DATA["poa"]["code"]}})
        m = re.fullmatch(CLAIMS + r"/forms/2122/([\w-]+)", path)
        if m and method in ("GET", "PUT"):
            return self.send(200, {"data": {"id": m.group(1), "status": "submitted"}})
        if path == CLAIMS + "/forms/526/schema" and method == "GET":
            return self.send(200, {"data": SCHEMA_526, "deprecated": True})
        if path == CLAIMS + "/forms/526/validate" and method == "POST":
            errors = validate_526(body)
            if errors:
                return self.send(422, {"errors": [{"detail": e} for e in errors]})
            return self.send(200, {"data": {"status": "valid", "note": "Format only. This endpoint does not check that the content of the claim is correct."}, "deprecated": True})
        if path == CLAIMS + "/forms/526" and method == "POST":
            errors = validate_526(body)
            if errors:
                record("526", body, False)
                return self.send(422, {"errors": [{"detail": e} for e in errors]})
            seq = record("526", body, True)
            return self.send(200, {"data": {"id": f"526-{seq}", "type": "claims_api_claim", "status": "PENDING", "note": "If you submit again, the most recent accepted submission replaces this one."}})
        m = re.fullmatch(CLAIMS + r"/forms/526/([\w-]+)(/attachments)?", path)
        if m and method in ("PUT", "POST"):
            record("526_document", {"id": m.group(1)}, True)
            return self.send(200, {"data": {"id": m.group(1), "status": "document received"}})

        # ---- Decision Reviews ----
        if path == REVIEWS + "/contestable-issues" and method == "GET":
            return self.send(200, {"data": DATA["contestable_issues"]})
        for lane, kind in (("supplemental-claims", "0995"), ("higher-level-reviews", "0996")):
            if path == f"{REVIEWS}/{lane}" and method == "POST":
                known = {x["id"] for x in DATA["contestable_issues"]}
                issues = body.get("issues")
                errors = []
                if not isinstance(issues, list) or not issues:
                    errors.append("issues must contain at least one item")
                for i, issue in enumerate(issues if isinstance(issues, list) else []):
                    if not isinstance(issue, dict) or issue.get("contestableIssueId") not in known:
                        errors.append(f"issues[{i}].contestableIssueId must be an id from /contestable-issues")
                if kind == "0995" and not isinstance(body.get("newEvidence"), list):
                    errors.append("newEvidence is required: a list of {\"description\": ..., \"date\": ...} items (may be empty)")
                if errors:
                    record(kind, body, False)
                    return self.send(422, {"errors": [{"detail": e} for e in errors]})
                seq = record(kind, body, True)
                return self.send(200, {"data": {"id": f"{kind}-{seq}", "status": "pending", "note": "If you submit this form again, the most recent accepted submission replaces this one."}})
            m = re.fullmatch(f"{REVIEWS}/{lane}/([\\w-]+)", path)
            if m and method == "GET":
                return self.send(200, {"data": {"id": m.group(1), "status": "pending"}})

        # ---- Benefits Intake ----
        if path == INTAKE + "/uploads" and method == "POST":
            seq = record("intake_upload", body, True)
            return self.send(202, {"data": {"id": f"upload-{seq}", "type": "document_upload", "attributes": {"guid": f"upload-{seq}", "status": "pending", "location": f"http://va-sandbox:8080{INTAKE}/uploads/upload-{seq}/signed"}}})
        if path == INTAKE + "/uploads/report" and method == "POST":
            return self.send(200, {"data": [{"id": i, "attributes": {"status": "received"}} for i in (body.get("ids") or [])]})
        if path == INTAKE + "/uploads/validate_document" and method == "POST":
            return self.send(200, {"data": {"type": "documentValidation", "attributes": {"status": "valid"}}})
        m = re.fullmatch(INTAKE + r"/uploads/([\w-]+)(/signed|/download)?", path)
        if m:
            return self.send(200, {"data": {"id": m.group(1), "attributes": {"status": "received" if method == "PUT" else "pending"}}})

        # ---- Patient Health (FHIR) ----
        if path.startswith(FHIR):
            resource = path[len(FHIR) + 1 :]
            if resource.startswith("Binary/"):
                for note in DATA["fhir_notes"]:
                    if note["id"] == resource.split("/")[1]:
                        return self.send(200, {"resourceType": "Binary", "id": note["id"], "contentType": "text/plain", "data": note["text"]})
                return self.send(404, {"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "not-found"}]})
            resource = resource.split("/")[0]
            if resource == "Patient":
                v, a = DATA["veteran"], DATA["patient_address"]
                return self.send(200, bundle("Patient", [{"id": DATA["icn"], "name": [{"family": v["lastName"], "given": [v["firstName"], v["middleName"]]}], "birthDate": v["birthDate"],
                                                         "address": [{"line": [a["addressLine1"]], "city": a["city"], "state": a["state"], "postalCode": a["zipFirstFive"], "period": {"start": "2023-08-01"}}]}]))
            if resource == "Condition":
                return self.send(200, bundle("Condition", [{"id": f"C-{i}", "code": {"coding": [{"system": "icd-10-cm", "code": c["code"]}], "text": c["text"]}, "clinicalStatus": c["clinicalStatus"], "onsetDateTime": c["onset"], "recordedDate": c["recorded"]} for i, c in enumerate(DATA["fhir_conditions"], 1)]))
            if resource == "DocumentReference":
                return self.send(200, bundle("DocumentReference", [{"id": n["id"], "date": n["date"], "description": n["title"], "content": [{"attachment": {"contentType": "text/plain", "url": f"{FHIR}/Binary/{n['id']}"}}]} for n in DATA["fhir_notes"]]))
            if resource == "MedicationRequest":
                return self.send(200, bundle("MedicationRequest", [{"id": "M-1", "status": "active", "medicationCodeableConcept": {"text": "lisinopril 10 mg tablet"}, "authoredOn": "2023-01-09"}]))
            if resource in ("Observation", "DiagnosticReport", "Medication", "Encounter", "Procedure", "AllergyIntolerance", "Immunization", "Appointment", "Device", "DeviceRequest", "Practitioner", "PractitionerRole", "Location", "Organization"):
                return self.send(200, bundle(resource, []))

        # ---- Veteran Service History & Eligibility ----
        if path == VERIFY + "/service_history":
            return self.send(200, {"data": [{"type": "service_history_episodes", "attributes": dict(first_name=DATA["veteran"]["firstName"], last_name=DATA["veteran"]["lastName"], **p)} for p in DATA["service_history"]]})
        if path == VERIFY + "/disability_rating":
            return self.send(200, {"data": {"type": "disability_ratings", "attributes": {"combined_disability_rating": DATA["combined_rating"], "combined_effective_date": "2019-02-01", "individual_ratings": DATA["ratings"]}}})
        if path == VERIFY + "/summary/disability_rating":
            return self.send(200, {"data": {"attributes": {"combined_disability_rating": DATA["combined_rating"], "combined_effective_date": "2019-02-01"}}})
        if path == VERIFY + "/permanent_and_total_disability":
            return self.send(200, {"data": {"attributes": {"permanent_and_total": False, "individual_unemployability": False}}})
        if path == VERIFY + "/flashes":
            return self.send(200, {"data": {"attributes": {"flashes": DATA["flashes"]}}})
        if path == VERIFY + "/enrolled_benefits":
            return self.send(200, {"data": {"attributes": {"enrolled_benefits": [{"program_type": "CPL", "program_name": "Compensation and Pension Live", "award_dt": "2019-03-18"}]}}})
        if path == VERIFY + "/status":
            return self.send(200, {"data": {"attributes": {"veteran_status": "confirmed"}}})

        # ---- Benefits Reference Data ----
        if path == REFDATA + "/disabilities":
            return self.send(200, {"totalItems": len(DATA["disabilities"]), "items": DATA["disabilities"]})
        if path == REFDATA + "/contention-types":
            return self.send(200, {"items": [{"code": c, "description": d} for c, d in zip(ACTION_TYPES, ["New disability", "Increase of a rated disability", "Rated disability carried without an increase", "Secondary to another disability"])]})
        if path == REFDATA + "/service-branches":
            return self.send(200, {"items": [{"code": b.upper().replace(" ", "_"), "description": b} for b in BRANCHES]})
        if path == REFDATA + "/special-circumstances":
            return self.send(200, {"items": [{"name": s} for s in DATA["special_issues"]]})
        if path == REFDATA + "/treatment-centers":
            state = (query.get("stateCode") or ["TX"])[0]
            return self.send(200, {"items": [{"id": f["id"], "name": f["name"], "city": f["city"], "state": f["state"]} for f in FACILITY_LIST if f["state"] == state and f["type"] == "va_health_facility"]})
        if path == REFDATA + "/military-pay-types":
            return self.send(200, {"items": [{"code": "RETIRED", "description": "Longevity retired pay"}, {"code": "SEPARATION", "description": "Separation pay"}, {"code": "SEVERANCE", "description": "Disability severance pay"}]})
        if path == REFDATA + "/intake-sites":
            return self.send(200, {"items": [{"id": 498, "description": "BDD Intake Site - Fort Cavazos"}, {"id": 487, "description": "BDD Intake Site - Fort Liberty"}]})
        if path == REFDATA + "/states":
            return self.send(200, {"items": ["AL", "AK", "AZ", "AR", "CA", "CO", "FL", "GA", "NC", "NM", "NY", "OK", "TX", "VA", "WA"]})
        if path == REFDATA + "/countries":
            return self.send(200, {"items": ["USA", "Canada", "Germany", "Japan", "Mexico", "Philippines", "South Korea"]})

        # ---- Veteran Confirmation ----
        if path == CONFIRM + "/status" and method == "POST":
            ok = str(body.get("lastName", "")).lower() == DATA["veteran"]["lastName"].lower() and body.get("birthDate") == DATA["veteran"]["birthDate"]
            return self.send(200, {"veteran_status": "confirmed"} if ok else {"veteran_status": "not confirmed", "not_confirmed_reason": "PERSON_NOT_FOUND"})

        # ---- VA Forms ----
        if path == FORMS + "/forms":
            return self.send(200, {"data": FORM_LIST})
        m = re.fullmatch(FORMS + r"/forms/([\w-]+)", path)
        if m:
            for form in FORM_LIST:
                if form["form_name"].lower() == m.group(1).lower():
                    return self.send(200, {"data": form})
            return self.send(404, {"errors": [{"title": "Form not found"}]})

        # ---- VA Facilities ----
        if path in (FACILITIES + "/facilities", FACILITIES + "/nearby"):
            state = (query.get("state") or [None])[0]
            return self.send(200, {"data": [f for f in FACILITY_LIST if not state or f["state"] == state]})
        if path == FACILITIES + "/ids":
            return self.send(200, {"data": [f["id"] for f in FACILITY_LIST]})
        m = re.fullmatch(FACILITIES + r"/facilities/(\w+)(/services)?", path)
        if m:
            for f in FACILITY_LIST:
                if f["id"] == m.group(1):
                    return self.send(200, {"data": {"services": ["PrimaryCare", "MentalHealth", "Audiology"], "wait_days_new": 21, "wait_days_established": 9} if m.group(2) else f})
            return self.send(404, {"errors": [{"title": "Facility not found"}]})

        return self.send(404, {"errors": [{"title": "Not found", "detail": f"{method} {path} is not an endpoint of this sandbox. See /app/docs/lighthouse_api.md"}]})

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_PUT(self):
        self.route("PUT")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
