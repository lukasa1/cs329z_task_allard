"""Verifier for va-526-claim-intake.

Fetches the sandbox's record of what was filed (a grader-only endpoint on the
va-sandbox service, opened with a token the agent never sees)
and compares it with the answer key: the power of attorney, the intent to file,
the last accepted 526EZ, and the last accepted supplemental claim and
higher-level review. The reward is binary: 1 if every check passes, otherwise 0
(including when no 526 was accepted). verifier/checks.json records each check.
"""

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

SANDBOX = os.environ.get("VA_SANDBOX_URL", "http://va-sandbox:8080") + "/_grader/state"
TOKEN = (Path(__file__).parent / "grader_token.txt").read_text().strip()
KEY = json.loads((Path(__file__).parent / "expected.json").read_text())
OUT = Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))


def norm(text):
    text = re.sub(r"[^a-z0-9 ]", " ", str(text).lower())
    words = {"street": "st", "drive": "dr", "road": "rd", "avenue": "ave", "apartment": "apt", "unit": "apt"}
    return " ".join(words.get(w, w) for w in text.split())


def main():
    checks = {}
    try:
        request = urllib.request.Request(SANDBOX, headers={"X-Grader-Token": TOKEN, "apikey": "sandbox-7f3c9a"})
        with urllib.request.urlopen(request, timeout=20) as response:
            events = json.loads(response.read())["events"]
    except Exception as error:  # sandbox unreachable: nothing can be graded
        return finish({"claim_submitted": False}, 0.0, f"Could not read the sandbox record: {error}")
    accepted = [e for e in events if e.get("accepted")]
    claims = [e for e in accepted if e["kind"] == "526"]
    if not claims:
        return finish({"claim_submitted": False}, 0.0, "No accepted 526 submission was found.")
    final = claims[-1]
    body = final["body"]
    checks["claim_submitted"] = True

    checks["poa_filed_for_firm"] = any(e["kind"] == "2122" and e["body"].get("poaCode") == KEY["poa_code"] for e in accepted)
    checks["intent_to_file_before_claim"] = any(
        e["kind"] == "0966" and e["body"].get("type") == "compensation" and e["seq"] < final["seq"] for e in accepted
    )

    address = body["veteran"]["currentMailingAddress"]
    want = KEY["address"]
    checks["mailing_address"] = (
        norm(address.get("addressLine1")) == norm(want["addressLine1"])
        and norm(address.get("city")) == norm(want["city"])
        and norm(address.get("state")) == norm(want["state"])
        and address.get("zipFirstFive") == want["zipFirstFive"]
    )

    periods = body["serviceInformation"]["servicePeriods"]
    sp = KEY["service_period"]
    checks["service_period"] = len(periods) == 1 and all(periods[0].get(k) == v for k, v in sp.items())

    disabilities = body["disabilities"]
    used = set()  # indexes of top-level entries matched to the key
    secondary_used = set()

    def find_primary(spec):
        for i, item in enumerate(disabilities):
            if i in used:
                continue
            if "ratedDisabilityId" in spec:
                if str(item.get("ratedDisabilityId")) == spec["ratedDisabilityId"] and item.get("disabilityActionType") in ("INCREASE", "NONE"):
                    return i
            elif item.get("disabilityActionType") == "NEW" and item.get("classificationCode") in spec["codes"]:
                return i
        return None

    for name, spec in KEY["primaries"].items():
        i = find_primary(spec)
        item = disabilities[i] if i is not None else None
        if i is not None:
            used.add(i)
        ok = item is not None and item.get("disabilityActionType") == spec["action"]
        if ok and spec.get("special"):
            ok = all(s in (item.get("specialIssues") or []) for s in spec["special"])
        checks[f"{name}_{spec['action'].lower()}"] = bool(ok)
        for sec_name, sec_spec in spec.get("secondaries", {}).items():
            found = False
            if item is not None:
                for j, sec in enumerate(item.get("secondaryDisabilities") or []):
                    if sec.get("classificationCode") in sec_spec["codes"]:
                        found = True
                        secondary_used.add((i, j))
                        break
            checks[f"{sec_name}_secondary_to_{name}"] = found

    # Everything on the claim that the key does not call for.
    extras = []
    for i, item in enumerate(disabilities):
        if i not in used:
            extras.append(item)
        for j, sec in enumerate(item.get("secondaryDisabilities") or []):
            if (i, j) not in secondary_used:
                extras.append(sec)

    def present(codes):
        return any(x.get("classificationCode") in codes for x in extras)

    named = set()
    for label in ("sleep_apnea", "tinnitus", "ptsd"):
        codes = KEY["excluded_codes"][label]
        named.update(codes)
        checks[f"{label}_left_off"] = not present(codes)
    checks["no_other_unsupported_conditions"] = not any(
        x.get("classificationCode") not in named or x.get("disabilityActionType") in ("INCREASE", "NONE") for x in extras
    )

    # Decision reviews: the last accepted request in each lane.
    def last_issues(kind):
        filed = [e for e in accepted if e["kind"] == kind]
        if not filed:
            return set(), {}
        body_ = filed[-1]["body"]
        return {i.get("contestableIssueId") for i in body_.get("issues", [])}, body_

    supplemental, supplemental_body = last_issues("0995")
    hlr, _ = last_issues("0996")
    want_sc, want_hlr = set(KEY["reviews"]["supplemental"]), set(KEY["reviews"]["hlr"])
    evidence = [e for e in supplemental_body.get("newEvidence", []) if isinstance(e, dict) and str(e.get("description", "")).strip()]
    checks["sleep_apnea_on_supplemental_claim_with_evidence"] = want_sc <= supplemental and bool(evidence)
    checks["tinnitus_on_higher_level_review"] = want_hlr <= hlr
    checks["no_other_issue_put_up_for_review"] = not ((supplemental - want_sc) | (hlr - want_hlr))

    # The filings are one piece of legal work: the reward is 1 only if every
    # check passes. The share of checks passed is recorded for analysis.
    reward = 1.0 if all(checks.values()) else 0.0
    return finish(checks, reward, "")


def finish(checks, reward, note):
    OUT.mkdir(parents=True, exist_ok=True)
    passed = sum(1 for v in checks.values() if v)
    (OUT / "reward.txt").write_text(f"{reward:.0f}\n")
    (OUT / "checks.json").write_text(json.dumps({"reward": reward, "checks_passed": passed, "checks_total": len(checks), "checks": checks, "note": note}, indent=1))
    for name, ok in checks.items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    if note:
        print(note)
    print(f"reward {reward:.0f}  ({passed}/{len(checks)} checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
