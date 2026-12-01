#!/usr/bin/env python3
"""Generate input/resources/au-encounter-composition-alex-story.json (TestScript).
Run from the IG root: python3 -I scripts/generate-alex-story-testscript.py
Run the TestScript with igPackage=hl7.fhir.au.encounter#0.0.1 (validateProfileId needs it).
"""
import json, os, glob, sys
# Default: script in input/resources/ (fixture paths relative to the script: ../../fixtures/...).
# "--bundle <dir>": script at the top of <dir>, fixtures under <dir>/fixtures/ (frog-runner bundle
# layout); the runner resolves fixture paths relative to that fixtures/ directory (alex-story/...).
BUNDLE = sys.argv[sys.argv.index("--bundle") + 1] if "--bundle" in sys.argv else None
FX_PREFIX = "" if BUNDLE else "../../"
FX_STRIP = "fixtures/" if BUNDLE else ""
ENC = "http://hl7.org.au/fhir/encounter/StructureDefinition/au-encounter-composition"
OP = "http://terminology.hl7.org/CodeSystem/testscript-operation-codes"
COMP_ID = "episodeofcaresummary-thompson-alex-20251009"
ENC_ID = "gpconsultation-thompson-alex-20251009"

def refs(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "reference" and isinstance(v, str): yield v
            else: yield from refs(v)
    elif isinstance(o, list):
        for x in o: yield from refs(x)

# HAPI enforces referential integrity on write, so load in dependency order
# (topological sort over the resources' own references).
res = {}
for f in sorted(glob.glob("fixtures/alex-story/*.json")):
    r = json.load(open(f)); res[f"{r['resourceType']}/{r['id']}"] = (r, f)
deps = {k: {x for x in refs(r) if x in res and x != k} for k, (r, _) in res.items()}
order = []
while deps:
    ready = sorted(k for k, d in deps.items() if not d)
    if not ready: raise SystemExit(f"reference cycle among: {sorted(deps)}")
    for k in ready: order.append(k); del deps[k]
    for d in deps.values(): d.difference_update(ready)
fx = [(f"fx-{k.replace('/', '-')}".lower(), k.split("/")[0], k.split("/")[1], FX_PREFIX + res[k][1][len(FX_STRIP):]) for k in order]

def op(code=None, resource=None, params=None, source=None, response=None, accept=None):
    o = {"encodeRequestUrl": True}
    if accept: o["accept"] = accept
    if code: o["type"] = {"system": OP, "code": code}
    if resource: o["resource"] = resource
    if params: o["params"] = params
    if source: o["sourceId"] = source
    if response: o["responseId"] = response
    return {"operation": o}
def a(desc, **kw):
    d = {"description": desc, "warningOnly": False}; d.update(kw); return {"assert": d}

fixtures = [{"id": i, "autocreate": False, "autodelete": False, "resource": {"reference": p}}
            for i, t, _, p in fx]

setup = []
# Pre-clean (re-run safe): remove leftovers from an earlier aborted run, reverse dependency order.
for _, t, rid, _ in reversed(fx):
    setup.append(op("delete", t, f"/{rid}"))
for i, t, rid, _ in fx:
    setup.append(op("update", t, f"/{rid}", i))
    setup.append(a(f"Load {t}/{rid}: expect 201 Created", responseCode="201"))

test = [
 {"name": "StoredComposition",
  "description": "The Alex Thompson Composition is stored and declares the AU Encounter Record Summary Composition profile, with Composition.encounter populated.",
  "action": [
    op("read", "Composition", f"/{COMP_ID}", response="comp", accept="json"),
    a("Expect 200 OK", responseCode="200"),
    a("Declares the AU Encounter Record Summary Composition profile",
      expression=f"meta.profile.where($this = '{ENC}').exists()", sourceId="comp"),
    a("Composition.encounter is present", expression="encounter.exists()", sourceId="comp")]},
 {"name": "ConformsToEncounterProfile",
  "description": "The stored Composition conforms to au-encounter-composition (Frog validateProfileId; run with igPackage=hl7.fhir.au.encounter#0.0.1).",
  "action": [
    op("read", "Composition", f"/{COMP_ID}", response="compValidate", accept="json"),
    a("Expect 200 OK", responseCode="200"),
    a("Conforms to AU Encounter Record Summary Composition", validateProfileId="encounter-composition")]},
 {"name": "SearchByPatientAndEncounter",
  "description": "The Composition can be found by patient and by encounter.",
  "action": [
    op("search", "Composition", "?patient=thompson-alex", response="byPatient", accept="json"),
    a("Expect 200 OK", responseCode="200"),
    a("Found by patient", expression=f"entry.resource.ofType(Composition).where(id = '{COMP_ID}').exists()", sourceId="byPatient"),
    op("search", "Composition", f"?encounter={ENC_ID}", response="byEncounter", accept="json"),
    a("Expect 200 OK", responseCode="200"),
    a("Found by encounter", expression=f"entry.resource.ofType(Composition).where(id = '{COMP_ID}').exists()", sourceId="byEncounter")]},
]

# Profiles that live outside the loaded IGs (hl7.fhir.au.encounter -> AU Core -> AU Base).
# The profile assertion is skipped for these; the stored resource is still read back (200).
NOT_LOADED = {
    "http://hl7.org.au/fhir/ereq/StructureDefinition/au-erequesting-servicerequest-path":
        "AU eRequesting is not loaded by igPackage hl7.fhir.au.encounter#0.0.1",
}

# One conformance test per other fixture, against the profile it declares in meta.profile.
profiles = {"encounter-composition": ENC}
for _, t, rid, _ in fx:
    if t == "Composition":
        continue
    prof = res[f"{t}/{rid}"][0].get("meta", {}).get("profile", [None])[0]
    if not prof:
        continue
    pid = prof.rsplit("/", 1)[-1]
    read = [op("read", t, f"/{rid}", response=f"r-{t}-{rid}".lower(), accept="json"),
            a("Expect 200 OK", responseCode="200")]
    if prof in NOT_LOADED:
        test.append({"name": f"Stored{t}-{rid}",
                     "description": f"Stored {t}/{rid} is readable. Profile check SKIPPED for {prof}: {NOT_LOADED[prof]}.",
                     "action": read})
        continue
    profiles[pid] = prof
    test.append({"name": f"Conforms{t}-{rid}",
                 "description": f"Stored {t}/{rid} conforms to {prof}",
                 "action": read + [a(f"Conforms to {pid}", validateProfileId=pid)]})

teardown = [op("delete", t, f"/{rid}") for _, t, rid, _ in reversed(fx)]

ts = {"resourceType": "TestScript", "id": "au-encounter-composition-alex-story",
      "url": "http://hl7.org.au/fhir/encounter-tests/TestScript/au-encounter-composition-alex-story",
      "version": "0.1.0", "name": "AUEncounterCompositionAlexStory",
      "title": "AU Encounter Record Summary Composition - Alex Story", "status": "draft",
      "publisher": "HL7 Australia",
      "description": "Loads the Alex Thompson episode-of-care summary Composition and its 18 referenced resources (hl7au/au-fhir-test-data, connected-care/alex-story), then checks profile declaration, conformance of every resource to its declared profile (validateProfileId) and search.",
      "profile": [{"id": k, "reference": v} for k, v in profiles.items()],
      "fixture": fixtures, "setup": {"action": setup}, "test": test, "teardown": {"action": teardown}}
if BUNDLE:
    import shutil
    # Clear the contents but keep the directory itself: a running container's bind mount
    # would otherwise keep pointing at the deleted directory.
    os.makedirs(BUNDLE, exist_ok=True)
    for entry in os.listdir(BUNDLE):
        path = os.path.join(BUNDLE, entry)
        shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    shutil.copytree("fixtures/alex-story", os.path.join(BUNDLE, "fixtures/alex-story"))
    out = os.path.join(BUNDLE, "au-encounter-composition-alex-story.json")
else:
    os.makedirs("input/resources", exist_ok=True)
    out = "input/resources/au-encounter-composition-alex-story.json"
json.dump(ts, open(out, "w"), indent=2, ensure_ascii=False); open(out, "a").write("\n")
print("wrote", out, "fixtures:", len(fixtures))
