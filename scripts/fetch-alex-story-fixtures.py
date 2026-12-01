import json, sys, urllib.request, urllib.error, os, re
base="https://raw.githubusercontent.com/hl7au/au-fhir-test-data/master/au-fhir-test-data-set/connected-care/alex-story/"
out=sys.argv[1]; os.makedirs(out,exist_ok=True)
seen={}; missing=[]
def refs(o):
    if isinstance(o,dict):
        for k,v in o.items():
            if k=="reference" and isinstance(v,str): yield v
            else: yield from refs(v)
    elif isinstance(o,list):
        for x in o: yield from refs(x)
def get(ref):
    if ref in seen or ref.startswith("#"): return
    m=re.fullmatch(r"([A-Z][A-Za-z]+)/([A-Za-z0-9.\-]+)",ref)
    if not m: missing.append((ref,"not a relative Type/id reference")); seen[ref]=None; return
    t,i=m.groups(); name=f"{t}-{i}.json"
    try: data=urllib.request.urlopen(base+name,timeout=30).read()
    except urllib.error.HTTPError as e: missing.append((ref,f"HTTP {e.code}")); seen[ref]=None; return
    res=json.loads(data); seen[ref]=name
    open(os.path.join(out,name),"wb").write(data)
    for r in refs(res): get(r)
root="Composition-episodeofcaresummary-thompson-alex-20251009.json"
data=urllib.request.urlopen(base+root,timeout=30).read(); open(os.path.join(out,root),"wb").write(data)
for r in refs(json.loads(data)): get(r)
# Local modification: also declare the AU Encounter Record Summary Composition profile
cp=os.path.join(out,root); c=json.load(open(cp))
enc="http://hl7.org.au/fhir/encounter/StructureDefinition/au-encounter-composition"
if enc not in c["meta"]["profile"]: c["meta"]["profile"].append(enc)
json.dump(c,open(cp,"w"),indent=2,ensure_ascii=False)
print("fetched",len([v for v in seen.values() if v])+1,"files")
for n in sorted(v for v in seen.values() if v): print(" ",n)
print("MISSING:",missing)
