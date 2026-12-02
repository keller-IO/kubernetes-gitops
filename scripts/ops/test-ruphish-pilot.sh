#!/usr/bin/env bash
# Only local synthetic fixtures. No registry pushes, cluster APIs or real mail.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
output="${1:?Usage: test-ruphish-pilot.sh OUTPUT_DIRECTORY ARTIFACT_JSON}"
artifact="${2:?Provide the verified artifact.json from ruphish-build}"
exec python3 "$root/images/ruphish/pilot_contract.py" "$artifact" "$output"
