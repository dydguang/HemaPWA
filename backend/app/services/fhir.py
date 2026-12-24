"""Small R4 collection for reviewed lab rows. No external requests."""
from datetime import date, datetime
from math import isfinite
from uuid import uuid4


def _entry(resource):
    uid = str(uuid4())
    return {"fullUrl": f"urn:uuid:{uid}", "resource": {"id": uid, **resource}}


def _effective(raw):
    if not raw:
        return None
    try:
        if len(raw) == 10:
            return date.fromisoformat(raw).isoformat()
        stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if stamp.tzinfo:
            return stamp.isoformat()
        return stamp.date().isoformat()
    except (ValueError, TypeError):
        return None


def lab_bundle(labs):
    patient = _entry({"resourceType": "Patient"})
    entries = [patient]
    for lab in labs:
        code = {"text": (lab.item_name or "").strip() or "Unspecified lab"}
        if lab.standard_code:
            code["coding"] = [{
                "system": "https://github.com/dydguang/HemaPWA/CodeSystem/labs",
                "code": lab.standard_code,
            }]
        observation = {
            "resourceType": "Observation",
            "status": "unknown",  # A reviewed draft does not establish a lab's final status.
            "category": [{"coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                "code": "laboratory",
            }]}],
            "code": code,
            "subject": {"reference": patient["fullUrl"]},
        }
        when = _effective(lab.measured_at)
        if when:
            observation["effectiveDateTime"] = when
        if lab.value is not None and isfinite(lab.value):
            quantity = {"value": lab.value}
            if (lab.unit or "").strip():
                quantity["unit"] = lab.unit.strip()
            observation["valueQuantity"] = quantity
        else:
            observation["dataAbsentReason"] = {"text": "No finite numeric result recorded"}
        entries.append(_entry(observation))
    return {"resourceType": "Bundle", "type": "collection", "entry": entries}
