#!/bin/bash
# Run the Test IG against a throwaway AU HAPI server using the frog-runner container.
#
# Prereq: sut/build-image.sh <ig-package.tgz> has been run (builds the HAPI image and
#         build/package/cache, the package cache the runner mounts for igPackage).
# Output: reports/junit.xml (one case per test), reports/junit-actions.xml (Frog's own: one case per
#         action), reports/testreport.json, reports/report.md, reports/run.json, reports/sut.log
# Exit:   0 if the run COMPLETED and every script succeeded, 1 otherwise
#         (the runner's HTTP status is 200 even when tests fail, so this script checks it).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"

SUT_IMAGE="${SUT_IMAGE:-frog-sut-au:dev}"
RUNNER_IMAGE="${RUNNER_IMAGE:-registry.gitlab.com/fhirfrog/frog-runner:latest}"
IG_PACKAGE="${IG_PACKAGE:-hl7.fhir.au.encounter#0.0.1}"
TX_SERVER="${TX_SERVER:-https://tx.dev.hl7.org.au/fhir}"
NET=frog-ci; SUT=frog-ci-sut; RUNNER=frog-ci-runner
SUT_PORT="${SUT_PORT:-8091}"; RUNNER_PORT="${RUNNER_PORT:-8092}"
OUT="$ROOT/reports"

[ -d build/package/cache ] || { echo "build/package/cache missing: run sut/build-image.sh <ig-package.tgz> first" >&2; exit 1; }
cleanup() { docker rm -f "$RUNNER" "$SUT" >/dev/null 2>&1 || true; }
trap cleanup EXIT; cleanup

python3 -I scripts/generate-alex-story-testscript.py --bundle build/bundle
mkdir -p "$OUT"
docker network create "$NET" >/dev/null 2>&1 || true

echo "Starting SUT ($SUT_IMAGE)..."
docker run -d --name "$SUT" --network "$NET" -p "127.0.0.1:$SUT_PORT:8080" "$SUT_IMAGE" >/dev/null
for i in $(seq 1 180); do   # up to 15 min: HAPI installs the IGs on first start
  [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$SUT_PORT/fhir/metadata")" = 200 ] && break
  [ -n "$(docker ps -q --filter "name=^$SUT$")" ] || { echo "SUT exited:" >&2; docker logs --tail 40 "$SUT" >&2; exit 1; }
  sleep 5
done
[ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$SUT_PORT/fhir/metadata")" = 200 ] || { echo "SUT not ready" >&2; exit 1; }

echo "Starting runner ($RUNNER_IMAGE)..."
docker run -d --name "$RUNNER" --network "$NET" -p "127.0.0.1:$RUNNER_PORT:8080" \
  -v "$ROOT/build/bundle:/data/bundle:ro" -v "$ROOT/build/package/cache:/root/.fhir/packages" "$RUNNER_IMAGE" >/dev/null
for i in $(seq 1 60); do
  [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$RUNNER_PORT/api/version")" = 200 ] && break; sleep 2
done

BODY=$(python3 -I -c "import json,sys;print(json.dumps({'bundlePath':'/data/bundle','serverUrl':'http://$SUT:8080/fhir','igPackage':sys.argv[1],'terminologyServerUrl':sys.argv[2]}))" "$IG_PACKAGE" "$TX_SERVER")
ID=$(curl -s -m 30 -X POST "http://127.0.0.1:$RUNNER_PORT/api/v1/runs" -H 'Content-Type: application/json' -d "$BODY" \
     | python3 -I -c "import sys,json;print(json.load(sys.stdin)['id'])")
echo "Run $ID"
STATUS=RUNNING
for i in $(seq 1 360); do   # up to 30 min (first run downloads IG dependencies)
  STATUS=$(curl -s -m 10 "http://127.0.0.1:$RUNNER_PORT/api/v1/runs/$ID" | python3 -I -c "import sys,json;print(json.load(sys.stdin)['status'])")
  [ "$STATUS" != RUNNING ] && [ "$STATUS" != QUEUED ] && break; sleep 5
done

curl -s -m 30 "http://127.0.0.1:$RUNNER_PORT/api/v1/runs/$ID" -o "$OUT/run.json"
for f in "junit-xml:junit-actions.xml" "testreport-json:testreport.json" "md:report.md"; do
  curl -s -m 60 "http://127.0.0.1:$RUNNER_PORT/api/v1/runs/$ID/report?format=${f%%:*}" -o "$OUT/${f##*:}" || true
done
docker logs "$SUT" > "$OUT/sut.log" 2>&1 || true
python3 -I scripts/testreport_to_junit.py "$OUT/run.json" "$OUT/junit.xml" --testscript build/bundle/au-encounter-composition-alex-story.json || echo "JUnit conversion failed; see junit-actions.xml" >&2

python3 -I - "$OUT/run.json" "$STATUS" <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); status = sys.argv[2]
res = d.get("results", [])
bad = [r for r in res if not r.get("success")]
print(f"status={status} scripts={len(res)} failed={len(bad)} error={d.get('errorMessage')}")
for r in bad: print(" FAIL", r.get("fileName"), "-", str(r.get("message"))[:500])
sys.exit(0 if status == "COMPLETED" and res and not bad else 1)
PY
