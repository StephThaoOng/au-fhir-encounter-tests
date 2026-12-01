#!/bin/bash
# Build the AU HAPI test image.  Usage: sut/build-image.sh <ig-package.tgz> [image-tag]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$HERE/.."
PKG="${1:?usage: sut/build-image.sh <ig-package.tgz> [image-tag]}"; TAG="${2:-frog-sut-au:dev}"
# Keep build/package/cache between runs: it holds the IG dependencies the runner downloads (~350 MB).
rm -rf "$ROOT/build/package/sut" && mkdir -p "$ROOT/build/package"
python3 -I "$ROOT/scripts/prepare_ig_package.py" "$PKG" "$ROOT/build/package"
CTX="$ROOT/build/sut-context"; rm -rf "$CTX" && mkdir -p "$CTX"
cp "$HERE/Dockerfile" "$HERE/application.yaml" "$ROOT/build/package/sut/au-encounter.tgz" "$CTX/"
docker build -t "$TAG" "$CTX"
