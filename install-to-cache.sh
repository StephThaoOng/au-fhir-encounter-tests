#!/bin/bash
# Installs this Test IG's real IG-Publisher-built package (output/package.tgz) into the local
# FHIR package cache (~/.fhir/packages) under its concrete version, not "#dev"/"#current".
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PACKAGE_TGZ="$HERE/output/package.tgz"
PACKAGE_ID="hl7.fhir.au.encounter.tests"
VERSION="0.1.0"
CACHE_DIR="$HOME/.fhir/packages/${PACKAGE_ID}#${VERSION}"

if [ ! -f "$PACKAGE_TGZ" ]; then
  echo "Missing $PACKAGE_TGZ - run the IG Publisher first (see README)." >&2
  exit 1
fi

rm -rf "$HOME/.fhir/packages/${PACKAGE_ID}#dev" "$CACHE_DIR"
mkdir -p "$CACHE_DIR"
tar -xzf "$PACKAGE_TGZ" -C "$CACHE_DIR"

echo "Installed ${PACKAGE_ID}#${VERSION} into ${CACHE_DIR}"
find "$CACHE_DIR/package" -iname "TestScript-*.json" | wc -l | xargs echo "TestScripts:"
