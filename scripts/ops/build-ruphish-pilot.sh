#!/usr/bin/env bash
# Local, pinned source build and complete security evidence. Never publishes.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
recipe="$root/images/ruphish"
output="${1:?Usage: build-ruphish-pilot.sh OUTPUT_DIRECTORY}"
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
work="$(mktemp -d "${TMPDIR:-/tmp}/ruphish-build.XXXXXX")"
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work/result" "$work/source"
source_ref="$(<"$recipe/source-ref.txt")"
[[ "$source_ref" =~ ^[a-f0-9]{40}$ ]]
[[ "$(jq -r .source_commit "$recipe/inputs.json")" == "$source_ref" ]]
git -C "$work/source" init --quiet
git -C "$work/source" remote add origin https://github.com/srothgan/ruphish.git
git -C "$work/source" fetch --quiet --depth 1 origin "$source_ref"
git -C "$work/source" -c advice.detachedHead=false checkout --quiet --detach FETCH_HEAD
[[ "$(git -C "$work/source" rev-parse HEAD)" == "$source_ref" ]]
python3 "$recipe/source_patches.py" "$work/source" "$recipe" > "$work/result/source-patches.json"
mkdir -p "$work/source/pilot-tools"
cp "$recipe/collect_reports.py" "$recipe/source-ref.txt" "$work/source/pilot-tools/"
cp "$work/result/source-patches.json" "$work/source/pilot-tools/"
cp "$recipe/Containerfile" "$work/source/Containerfile.pilot"
printf '.git\ntarget\ndist\nnode_modules\n**/node_modules\nContainerfile.pilot\n' > "$work/source/.containerignore"
run_id="$(cat /proc/sys/kernel/random/uuid)"
tools="localhost/ruphish-pilot-tools:run-$run_id"
candidate="localhost/ruphish-pilot-candidate:run-$run_id"
canonical="localhost/ruphish-pilot:git-${source_ref:0:12}"
args=(--layers --memory "$(jq -r .build_memory "$recipe/inputs.json")"
  --cpu-quota 200000 --file "$work/source/Containerfile.pilot")
for pair in "NODE_IMAGE node" "RUST_IMAGE rust" "RUNTIME_IMAGE runtime"; do
  read -r key field <<< "$pair"
  value="$(jq -r --arg field "$field" '.[$field]' "$recipe/inputs.json")"
  [[ "$value" =~ @sha256:[a-f0-9]{64}$ ]]
  args+=(--build-arg "$key=$value")
done
args+=(--build-arg "SOURCE_COMMIT=$source_ref"
  --build-arg "GLIBC_VERSION=$(jq -r .runtime_packages.glibc "$recipe/inputs.json")"
  --build-arg "CA_BUNDLE_VERSION=$(jq -r .runtime_packages.ca_certificates_bundle "$recipe/inputs.json")"
  --build-arg "CURL_VERSION=$(jq -r .runtime_packages.curl "$recipe/inputs.json")"
  --build-arg "LIBGCC_VERSION=$(jq -r .runtime_packages.libgcc "$recipe/inputs.json")"
  --build-arg "TRUNK_SHA256=$(jq -r .trunk_sha256 "$recipe/inputs.json")"
  --build-arg "DENY_SHA256=$(jq -r .cargo_deny_sha256 "$recipe/inputs.json")"
  --build-arg "BINDGEN_SHA256=$(jq -r .wasm_bindgen_sha256 "$recipe/inputs.json")")
podman build "${args[@]}" --target tools --tag "$tools" "$work/source"
podman run --rm --memory 4g --cpus 2 --cap-drop=ALL \
  --security-opt=no-new-privileges --entrypoint python3 \
  --volume "$work/result:/out:Z" "$tools" /pilot/collect_reports.py /out
python3 "$recipe/check_reports.py" --source-only "$work/result/source-reports.json"
podman build "${args[@]}" --target runtime --tag "$candidate" "$work/source"
image_id="$(podman image inspect "$candidate" --format '{{.Id}}')"
image_id="sha256:${image_id#sha256:}"
podman save --format docker-archive --output "$work/result/ruphish.docker.tar" "$candidate"
trivy image --scanners vuln --list-all-pkgs --input "$work/result/ruphish.docker.tar" \
  --format json --output "$work/result/trivy.json"
python3 - "$work/result" "$recipe/inputs.json" "$image_id" "$canonical" <<'PY'
import json, pathlib, sys
directory, inputs, image_id, ref = sys.argv[1:]
directory = pathlib.Path(directory)
bundle = json.loads((directory / "source-reports.json").read_text())
bundle.update(image_id=image_id, image_ref=ref,
              inputs=json.loads(pathlib.Path(inputs).read_text()))
bundle["reports"]["image"] = {
    "image_id": image_id, "exit_code": 0,
    "data": json.loads((directory / "trivy.json").read_text()),
}
(directory / "artifact.json").write_text(json.dumps(bundle, indent=2) + "\n")
PY
python3 "$recipe/check_reports.py" "$work/result/artifact.json"
podman save --format oci-archive --output "$work/result/ruphish.oci.tar" "$candidate"
manifest="$(skopeo inspect --format '{{.Digest}}' "oci-archive:$work/result/ruphish.oci.tar")"
python3 - "$work/result/artifact.json" "$manifest" <<'PY'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1])
data = json.loads(path.read_text())
data.update(manifest_digest=sys.argv[2], gates_passed=True)
path.write_text(json.dumps(data, indent=2) + "\n")
PY
(cd "$work/result" && sha256sum ruphish.oci.tar > archive.sha256)
podman tag "$image_id" "$canonical"
for name in source-patches.json source-reports.json cargo-deny.stdout cargo-deny.jsonl npm_root.json \
  npm_ui.json trivy.json ruphish.docker.tar ruphish.oci.tar archive.sha256 artifact.json; do
  mv -- "$work/result/$name" "$output/"
done
printf 'Local verified image: %s\nEvidence: %s\nNo registry or cluster changes.\n' \
  "$image_id" "$output"
