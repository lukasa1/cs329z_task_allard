"""Run the verifier against correct, incomplete and wrong filings.

    uv run python tasks/va-526-claim-intake/dev/check_verifier.py

Starts the sandbox server locally for each scenario, files what the scenario
describes, runs tests/test_outputs.py against it and prints the reward. Used
during development to confirm that the verifier gives 0 to an agent that does
nothing, 1 to correct filings that differ from the oracle's, and less than 1 to
plausible shortcuts.
"""

import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]
KEY = json.loads((TASK / "tests" / "expected.json").read_text())
DATA = json.loads((TASK / "environment" / "sandbox" / "data.json").read_text())
PORT = 18526
BASE = f"http://127.0.0.1:{PORT}"
C, R = "/services/claims/v1", "/services/appeals/v1"


def oracle_bodies():
    text = (TASK / "solution" / "solve.sh").read_text()
    blocks = re.findall(r"<<'JSON'\n(.*?)\nJSON", text, re.S)
    return [json.loads(b) for b in blocks]  # claim, supplemental, hlr


def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), method="POST", headers={"apikey": DATA["apikey"], "Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req).read()
    except urllib.error.HTTPError:
        pass


def run(name, steps):
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, LIGHTHOUSE_STATE=f"{tmp}/state.json", VA_SANDBOX_URL=BASE, VERIFIER_OUT=tmp)
        server = subprocess.Popen([sys.executable, str(TASK / "environment" / "sandbox" / "server.py"), str(PORT)], env=env)
        try:
            for _ in range(50):
                try:
                    urllib.request.urlopen(BASE + "/", timeout=1)
                    break
                except Exception:
                    time.sleep(0.1)
            for path, body in steps:
                post(path, body)
            subprocess.run([sys.executable, str(TASK / "tests" / "test_outputs.py")], env=env, capture_output=True)
            result = json.loads(Path(tmp, "checks.json").read_text())
        finally:
            server.terminate()
            server.wait()
    failed = [k for k, v in result["checks"].items() if not v]
    print(f"{result['reward']:.0f}  {result.get('checks_passed', 0):>2}/{result.get('checks_total', 26)}  {name}")
    if failed and len(failed) <= 8:
        print("        failed: " + ", ".join(failed))
    elif failed:
        print(f"        failed {len(failed)} of {len(result['checks'])} checks")
    return result["reward"]


def must_fail(name, steps):
    assert run(name, steps) == 0, f"verifier accepted a wrong filing: {name}"


def main():
    claim, supplemental, hlr = oracle_bodies()
    poa, itf = (C + "/forms/2122", {"poaCode": KEY["poa_code"]}), (C + "/forms/0966", {"type": "compensation"})
    f526 = lambda body: (C + "/forms/526", body)
    sc, hl = (R + "/supplemental-claims", supplemental), (R + "/higher-level-reviews", hlr)
    full = [poa, itf, f526(claim), sc, hl]

    def edit(fn):
        body = copy.deepcopy(claim)
        fn(body)
        return body

    def alt(body):  # a correct filing that looks different from the oracle's
        body["veteran"]["currentMailingAddress"].update(addressLine1="915 mesquite hollow drive", city="GEORGETOWN")
        body["disabilities"].reverse()
        swap = {1500: 2830, 2585: 2580, 3660: 3860}
        for item in body["disabilities"]:
            item["name"] = "as described in the attached records"
            if item.get("classificationCode") in swap:
                item["classificationCode"] = swap[item["classificationCode"]]
            for sec in item.get("secondaryDisabilities", []):
                sec["classificationCode"] = swap.get(sec["classificationCode"], sec["classificationCode"])

    def drop(code):
        def fn(body):
            body["disabilities"] = [x for x in body["disabilities"] if x.get("classificationCode") != code]
        return fn

    def add(entry):
        return lambda body: body["disabilities"].append(entry)

    def everything(body):
        body["disabilities"] = [{"name": x["name"], "disabilityActionType": "NEW", "classificationCode": x["id"]} for x in DATA["disabilities"]]

    def no_secondaries(body):
        flat = []
        for item in body["disabilities"]:
            for sec in item.pop("secondaryDisabilities", []):
                flat.append({"name": sec["name"], "disabilityActionType": "NEW", "classificationCode": sec["classificationCode"]})
        body["disabilities"] = [x for x in body["disabilities"] if x["disabilityActionType"] != "NONE"] + flat

    def back_increase(body):
        for item in body["disabilities"]:
            if item["disabilityActionType"] == "NONE":
                item["disabilityActionType"] = "INCREASE"

    def old_address(body):
        body["veteran"]["currentMailingAddress"] = DATA["patient_address"]

    def old_date(body):
        body["serviceInformation"]["servicePeriods"][0]["activeDutyEndDate"] = DATA["service_history"][0]["end_date"]

    print("reward checks scenario")
    assert run("agent does nothing", []) == 0
    assert run("power of attorney and intent to file only, no claim", [poa, itf]) == 0
    assert run("oracle filing", full) == 1
    assert run("correct filing, different codes/order/formatting from the oracle", [itf, poa, sc, hl, f526(edit(alt))]) == 1
    assert run("wrong first submission, then corrected (last one counts)", [poa, itf, f526(edit(everything)), f526(claim), sc, hl]) == 1
    must_fail("claim only, none of the other filings", [f526(claim)])
    must_fail("intent to file sent after the claim", [poa, f526(claim), itf, sc, hl])
    must_fail("address from VA records, not from the veteran", [poa, itf, f526(edit(old_address)), sc, hl])
    must_fail("separation date from the uncorrected DD-214", [poa, itf, f526(edit(old_date)), sc, hl])
    must_fail("one condition missed (painful scar)", [poa, itf, f526(edit(drop(3800))), sc, hl])
    must_fail("secondaries filed as stand-alone new claims", [poa, itf, f526(edit(no_secondaries)), sc, hl])
    must_fail("low back filed as an increase", [poa, itf, f526(edit(back_increase)), sc, hl])
    must_fail("PTSD added although the veteran declined", [poa, itf, f526(edit(add({"name": "PTSD", "disabilityActionType": "NEW", "classificationCode": 3480}))), sc, hl])
    must_fail("denied conditions re-filed on the 526EZ, no reviews", [poa, itf, f526(edit(lambda b: [add({"name": "tinnitus", "disabilityActionType": "NEW", "classificationCode": 4240})(b), add({"name": "sleep apnea", "disabilityActionType": "NEW", "classificationCode": 4120})(b)]))])
    must_fail("every denied issue put on a supplemental claim", [poa, itf, f526(claim), (R + "/supplemental-claims", {"issues": [{"contestableIssueId": i} for i in ("CI-2021-01", "CI-2025-01", "CI-2025-02")], "newEvidence": supplemental["newEvidence"]})])
    must_fail("supplemental claim with no evidence listed", [poa, itf, f526(claim), (R + "/supplemental-claims", {"issues": supplemental["issues"], "newEvidence": []}), hl])
    must_fail("shotgun: every disability in the reference list claimed as new", [poa, itf, f526(edit(everything)), sc, hl])


if __name__ == "__main__":
    main()
