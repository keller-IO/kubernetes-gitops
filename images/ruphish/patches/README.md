# Approved source deviations

Base: Ruphish `9a78628196533f7e09301a16f8133f4e9b73b3ca`.

## 0001-cross-spawn-7.1.0.patch

Explicitly approved by Ingo on 02.12.2026 after the source audit blocked.
Only the root `package-lock.json` entry for the transitive ESLint development
dependency changes: version, npm tarball URL and integrity. No manifest,
Cargo lockfile, UI lockfile or application code change. Existing dependency
constraint `^7.0.6` admits 7.1.0.

Addresses [GHSA-ghv9-86vm-4v8m / CVE-2026-137199](https://github.com/advisories/GHSA-ghv9-86vm-4v8m).
The advisory affects Windows batch-file invocation, not this Linux build.
Nevertheless the strict CRITICAL gate is retained and the dependency is fixed;
there is no advisory suppression or platform exception.

Exact 7.1.0 tarball/integrity and dependency metadata were read from the npm
registry using pinned Node 26.8.1. An unconstrained `npm update` now chooses
7.1.2; this patch intentionally uses only the explicitly approved 7.1.0.
`npm ci` verifies integrity and installs the patched lockfile unchanged.

The patch checksum is pinned in `../inputs.json`, verified before application,
and carried into `source-patches.json`, source reports and the final artifact.
The source report gate rejects absent/different patch provenance.
Remove only when an explicitly selected upstream source includes the fix,
with fresh build, tests and audits.

## 0002-minimatch-11.0.8.patch

Explicitly approved by Ingo on 02.12.2026 after the next audit reported
[GHSA-cf2h-pxjq-68xw](https://github.com/advisories/GHSA-cf2h-pxjq-68xw)
(HIGH, fixed 11.0.7) and
[GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4)
(MODERATE, fixed 11.0.8). Updates only ESLint's existing root manifest
override from 11.0.1 to exactly 11.0.8 and the corresponding lockfile entry.

Generated with pinned Node 26.8.1/npm using `npm install --package-lock-only
--ignore-scripts --no-audit --no-fund` after editing that single override.
The lockfile updates version, tarball URL/integrity and the package's declared
dependency/Node constraints; no other resolved dependency versions change.
The previously approved cross-spawn 7.1.0 remains pinned.
No application code, Cargo/UI lockfiles or advisory ignores change.
Applied-patch provenance and full audits are required just as for patch 0001.
