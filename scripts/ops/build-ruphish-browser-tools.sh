#!/usr/bin/env bash
# Test-only Playwright image for the local Ruphish pilot. Never published.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
recipe="$root/images/ruphish"
output="${1:?Usage: build-ruphish-browser-tools.sh OUTPUT_DIRECTORY}"
if [[ -L "$output" ]]; then
  printf 'Destination must not be a symlink: %s\n' "$output" >&2
  exit 1
fi
mkdir -p "$output"
output="$(realpath "$output")"
if [[ -n "$(find "$output" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
  printf 'Destination must be empty; use a fresh run directory: %s\n' "$output" >&2
  exit 1
fi
if [[ "$(findmnt -no FSTYPE -T "$output")" == tmpfs ]]; then
  printf 'Destination is tmpfs; evidence would not survive a reboot: %s\n' "$output" >&2
  exit 1
fi
# Portable work dir: CI runners lack machine-specific temp dirs.
work="$(mktemp -d "${TMPDIR:-/tmp}/ruphish-browser.XXXXXX")"
trap 'rm -rf -- "$work"' EXIT
source_ref="$(<"$recipe/source-ref.txt")"
inputs="$recipe/browser-inputs.json"
lockfile="$(jq -r .lockfile "$inputs")"
image="$(jq -r .playwright_image "$inputs")"
[[ "$image" =~ @sha256:[a-f0-9]{64}$ ]]
mkdir -p "$work/source" "$work/context" "$work/result"
git -C "$work/source" init --quiet
git -C "$work/source" remote add origin https://github.com/srothgan/ruphish.git
git -C "$work/source" fetch --quiet --depth 1 origin "$source_ref"
git -C "$work/source" -c advice.detachedHead=false checkout --quiet --detach FETCH_HEAD
[[ "$(git -C "$work/source" rev-parse HEAD)" == "$source_ref" ]]
lock_sha="$(sha256sum "$work/source/$lockfile" | cut -d' ' -f1)"
if [[ "$lock_sha" != "$(jq -r .lock_sha256 "$inputs")" ]]; then
  printf 'Upstream Playwright lockfile differs from approved pin\n' >&2
  exit 1
fi
cp "$work/source/$lockfile" "$work/source/$(dirname "$lockfile")/package.json" "$work/context/"
cp "$recipe/Containerfile.browser" "$work/context/Containerfile"
tag="localhost/ruphish-pilot-browser:run-$(cat /proc/sys/kernel/random/uuid)"
podman build --memory 4g --build-arg "PLAYWRIGHT_IMAGE=$image" --tag "$tag" "$work/context"
image_id="sha256:$(podman image inspect "$tag" --format '{{.Id}}' | sed 's/^sha256://')"
set +e
podman run --rm --cap-drop=ALL --security-opt=no-new-privileges --workdir /opt/e2e \
  --entrypoint npm "$tag" audit --json > "$work/result/npm_browser.json"
audit_status=$?
set -e
podman save --format docker-archive --output "$work/browser.docker.tar" "$tag"
trivy image --scanners vuln --input "$work/browser.docker.tar" \
  --format json --output "$work/result/trivy-browser.json"
python3 - "$work/result" "$inputs" "$source_ref" "$image_id" "$lock_sha" "$audit_status" <<'PY'
import json, pathlib, sys
directory, inputs, source, image_id, lock, status = sys.argv[1:]
directory = pathlib.Path(directory)
bundle = {
    "schema": 1, "source_commit": source, "published": False, "image_id": image_id,
    "inputs": json.loads(pathlib.Path(inputs).read_text()),
    "reports": {
        "npm_browser": {"source_commit": source, "lock_sha256": lock, "exit_code": int(status),
                        "data": json.loads((directory / "npm_browser.json").read_text())},
        "image": {"exit_code": 0, "data": json.loads((directory / "trivy-browser.json").read_text())},
    },
}
(directory / "browser-tools.json").write_text(json.dumps(bundle, indent=2) + "\n")
PY
python3 "$recipe/check_reports.py" --browser-tools "$work/result/browser-tools.json"
python3 - "$work/result/browser-tools.json" <<'PY'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1])
data = json.loads(path.read_text())
data["gates_passed"] = True
path.write_text(json.dumps(data, indent=2) + "\n")
PY
mv -- "$work/result/"* "$output/"
printf 'Local browser tools: %s (%s)\nEvidence: %s\nOS findings recorded, not gated.\n' \
  "$tag" "$image_id" "$output"
