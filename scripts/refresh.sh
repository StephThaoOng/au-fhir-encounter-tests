#!/bin/bash
# Regenerate fsh-generated/ by running SUSHI.
# Run this after any change to sushi-config.yaml or FSH files.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE/.."

sushi .
echo "fsh-generated/ refreshed."
