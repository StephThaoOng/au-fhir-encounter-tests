#!/usr/bin/env python3
"""Prepare the AU Encounter IG package for testing.

Usage: python3 -I scripts/prepare_ig_package.py <package.tgz> <outdir> [--core-version 3.0.0-ballot1]

Writes:
  <outdir>/cache/hl7.fhir.au.encounter#<ver>/package/...   copy for ~/.fhir/packages (Frog igPackage)
  <outdir>/sut/au-encounter.tgz                            copy for the HAPI image build

Both copies pin the hl7.fhir.au.core dependency (the IG says "current", which is not reproducible).
The HAPI copy also flips status draft -> active: HAPI's package installer rejects non-active resources
and 7.2.0 does not expose a setting for it. Test image only; the published IG is untouched.
"""
import io, json, os, re, shutil, sys, tarfile

def main():
    src, out = sys.argv[1], sys.argv[2]
    core = sys.argv[sys.argv.index("--core-version") + 1] if "--core-version" in sys.argv else "3.0.0-ballot1"
    members = []
    with tarfile.open(src) as t:
        for m in t.getmembers():
            members.append((m, t.extractfile(m).read() if m.isfile() else None))
    pkg = json.loads(next(d for m, d in members if m.name == "package/package.json"))
    ver = pkg["version"]

    def pinned(name, data):
        if name == "package/package.json":
            j = json.loads(data); j["dependencies"]["hl7.fhir.au.core"] = core
            return json.dumps(j, indent=2).encode()
        return data
    def activated(name, data):
        data = pinned(name, data)
        if name.startswith("package/") and name.count("/") == 1 and name.endswith(".json") and name != "package/package.json":
            data = re.sub(rb'("status" *: *)"draft"', rb'\1"active"', data)
        return data

    cache = os.path.join(out, "cache", f"{pkg['name']}#{ver}")
    shutil.rmtree(cache, ignore_errors=True)  # never leave files from an older build of this package
    for m, d in members:
        if m.isfile():
            p = os.path.join(cache, m.name); os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(pinned(m.name, d))
    os.makedirs(os.path.join(out, "sut"), exist_ok=True)
    with tarfile.open(os.path.join(out, "sut", "au-encounter.tgz"), "w:gz") as t:
        for m, d in members:
            if m.isfile():
                data = activated(m.name, d); ti = tarfile.TarInfo(m.name); ti.size = len(data); ti.mode = 0o644
                t.addfile(ti, io.BytesIO(data))
            else:
                t.addfile(m)
    print(f"{pkg['name']}#{ver}: core pinned to {core}; wrote {cache} and {out}/sut/au-encounter.tgz")

main()
