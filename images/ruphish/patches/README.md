# Approved source deviations

Base: Ruphish `9a78628196533f7e09301a16f8133f4e9b73b3ca`.

## 0001-cross-spawn-7.1.2.patch

Originally approved by Ingo on 02.12.2026 as 7.1.0 after the source audit
blocked; raised to 7.1.2 with explicit approval on 06.12.2026 after
[GHSA-w3gc-668g-rf8f](https://github.com/advisories/GHSA-w3gc-668g-rf8f)
(HIGH, published 04.12.2026, affects `>= 7.0.0, < 7.1.1`) blocked the fresh
build. Only the root `package-lock.json` entry for the transitive ESLint
development dependency changes: version, npm tarball URL and integrity. No
manifest, UI lockfile or application code change. Existing dependency
constraint `^7.0.6` admits 7.1.2; its declared dependencies equal 7.1.0's.

Addresses [GHSA-ghv9-86vm-4v8m / CVE-2026-137199](https://github.com/advisories/GHSA-ghv9-86vm-4v8m).
The advisory affects Windows batch-file invocation, not this Linux build.
Nevertheless the strict CRITICAL gate is retained and the dependency is fixed;
there is no advisory suppression or platform exception.

Both advisories affect Windows command invocation, not this Linux build.
Exact 7.1.2 tarball/integrity and dependency metadata were read from the npm
registry; this patch uses only the explicitly approved 7.1.2.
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
The approved cross-spawn version from patch 0001 remains pinned.
No application code, Cargo/UI lockfiles or advisory ignores change.
Applied-patch provenance and full audits are required just as for patch 0001.

## 0003-pin-project-lite-0.2.19.patch

Explicitly approved by Ingo on 06.12.2026 after `cargo deny check advisories`
rejected the upstream `Cargo.lock` entry `pin-project-lite` 0.2.17 as yanked
(0.2.15 to 0.2.18 are all yanked on crates.io; 0.2.19, published 02.12.2026,
is not). Not a RustSec advisory; the yank gate is kept, not ignored.
Changes only that `Cargo.lock` package entry: version and checksum, taken
from the crates.io index. 0.2.19 has no non-dev dependencies, as before, so
no other resolved crate changes; builds stay `--locked`.
This was the first approved deviation from the upstream Cargo.lock; patches
0005–0006 below record the additional explicitly approved updates.

## 0004-readiness-diagnostics.patch

Implements the diagnostic-only step in the approved
[readiness plan](../../../docs/superpowers/plans/2026-12-10-ruphish-readiness-diagnosis.md).
The application health service exposes `probe() -> ReadinessReport` with a
`ReadinessReason` and elapsed `Duration` measured with `tokio::time::Instant`.
The existing bool `ready()` remains a compatible wrapper. Startup, the single
non-queueing semaphore permit, the one-second storage deadline (including pool
acquisition), storage/schema check and post-I/O shutdown check remain unchanged.

The HTTP handler emits one warning for a failed probe, containing only a static
message, fixed `reason` (`not_serving`, `overlap`, `storage_error`,
`storage_timeout`, `draining`) and monotonic `elapsed_ms`. Successful probes and
liveness do not log. No storage error, SQL, credential or participant value is
logged; status, JSON, content type and `Cache-Control: no-store` are unchanged.
If shutdown overlaps a failing storage check, the storage error/timeout remains
the classification; a successful check completed after shutdown is `draining`.

Seven new Rust tests in `crates/ruphish-http/src/health.rs` exercise the real
service and router with controlled storage and paused Tokio time. They cover
startup/success, storage error and unchanged 503, exact deadline and permit
release, immediate overlap, irreversible drain including late successful I/O,
the public HTTP contract, and structured tracing capture for all five failure
codes with no successful-probe logs or dynamic storage text. Existing HTTP tests
also retain cancellation, HEAD and method checks. No dependency or lockfile
changes; the existing full source/runtime/browser-pilot gates still apply.

This patch only classifies failures. It does not fix a demonstrated cause or
establish production readiness. Do not reuse the previous artifact/provenance
or production tag: a new build, all gates and separate rollout approval are
required before any production image digest change.

## 0005-mail-json-security.patch

Explicitly approved by Ingo on 13.12.2026: `lettre` 0.11.26 and `serde_json`
1.0.157, then separately the necessary `email-encoding` 0.4.4. Changes only
the version and registry checksum of these three existing Cargo.lock entries:

| Crate | Previous | Approved | crates.io SHA256 |
|---|---|---|---|
| lettre | 0.11.24 | 0.11.26 | `35263186e88019728d6587ceb8f70b0ce8fd1b9eb53de5b0707fbf9aecff237e` |
| serde_json | 1.0.154 | 1.0.157 | `debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc` |
| email-encoding | 0.4.3 | 0.4.4 | `3a39e1f97267413d1585683852a5abb1dd99046e53ad175512f193565a1edc2b` |

Identity and dependency metadata come from the authoritative crates.io sparse
index (`le/tt/lettre`, `se/rd/serde_json`, `em/ai/email-encoding`). All selected
versions were non-yanked when inspected. Lettre's enabled `builder` feature now
requires `email-encoding ^0.4.4`; its new `email_address ^0.2.5` requirement is
already met by 0.2.9. Email-encoding's `memchr ^2.3` is already met by 2.8.3.
Serde-json has no changed normal dependency requirements. Existing manifest
constraints admit the approved versions; no manifests, dependency lists, other
crate identities, npm inputs, resource caps or advisory exceptions change.

The update addresses the fresh blocked Cargo audit: lettre
RUSTSEC-2026-0665 through RUSTSEC-2026-0669 and serde_json RUSTSEC-2026-0649,
RUSTSEC-2026-0650 and RUSTSEC-2026-0659. It is not a readiness-cause fix.
The SHA256-pinned patch must replay on the exact upstream with patches 0001–0004;
Cargo builds remain `--locked`. The scope regression applies the real patch
and verifies exactly the three approved versions/checksums while preserving
all other fixture fields and files. Source/pilot provenance must reject prior
artifacts without this patch. Fresh Cargo/npm audits, full source/runtime gates
and both complete browser-inclusive pilots remain required before release.

## 0006-serde-family-1.0.230.patch

Explicitly approved by Ingo on 13.12.2026 after the fresh audit with patch 0005
rejected `serde`, `serde_core` and `serde_derive` 1.0.229 as yanked. Updates
exactly these three existing Cargo.lock entries to 1.0.230:

| Crate | crates.io SHA256 |
|---|---|
| serde | `8437a8b4601ee770ce0c773480d21c760ee62f8fd64acfa662c4ab70a984f7a9` |
| serde_core | `10d1b8f4d9b0d838d1d99669695e4f1624eee663c864b8082bf19e9ee97d9d28` |
| serde_derive | `b0ae7ca74a3d1f19b1f0505dd53c9be96d8f4b54175516764124da7422cfb85e` |

Checksums, yank status and dependency requirements were independently read from
the authoritative sparse-index records `se/rd/serde`, `se/rd/serde_core` and
`se/rd/serde_derive`. All three 1.0.230 entries were non-yanked. The changed
exact internal requirements are satisfied by the same approved family update;
derive's other normal dependencies are unchanged. Existing manifest constraints
admit these versions. No other package, dependency list, manifest, resource cap
or advisory/yank exception changes. Builds remain `--locked`.

The real-patch scope regression verifies the exact versions/checksums and
preservation of all other fixture fields/files; old artifacts without this
patch must fail source provenance. The existing fresh audits, full source/
runtime gates and both browser-inclusive pilots remain required. This is not
a readiness-cause fix or rollout authorization.

## 0007-storage-phase-diagnostics.patch

Approved by Ingo on 21.12.2026:
[design](../../../docs/superpowers/specs/2026-12-21-ruphish-storage-phases-design.md),
[plan](../../../docs/superpowers/plans/2026-12-21-ruphish-storage-phases.md).
Applies after patches 0001–0006; no dependency, lockfile or query changes.

Adds optional provider diagnostics to the existing storage health interface.
PostgreSQL acquires the same SQLx pool connection explicitly, then executes
the same singleton-ID query. Acquisition includes SQLx ping and connection
setup; those subphases remain indistinguishable. SQLite/MySQL and storage
implementations without diagnostics keep their original check behavior.

Each probe owns its monotonic progress; cancellation drops the checked
future but leaves the current stage available to the readiness report.
The one-second deadline still includes acquisition and SQL, the semaphore
is still non-queueing, and the startup/overlap/schema/drain/HTTP contracts
remain unchanged. Failure logs add only `storage_phase` (`unclassified`,
`pool_acquire`, `sql_query`), optional `acquire_ms`/`sql_ms`, and optional
numeric `pool_size`/`pool_idle`. Pool counters are sampled independently
after the check and cannot establish client permit availability.
Successful probes and liveness still do not log; no SQL/error text,
connection details, credentials or participant values are recorded.

Controlled Tokio tests cover acquisition versus SQL timeout at the exact
original deadline, cancellation in both phases and independent progress on
the next probe, legacy-provider fallback and the exact structured-log field
allowlist. An additional real SQLx closed-PostgreSQL-pool test verifies
acquisition failure before SQL without contacting any database. Existing
HTTP cancellation/drain/HEAD/method/schema tests remain in force.

The source gate rejects old artifacts lacking patch 0007; the patch scope
regression restricts changes to the three health source files. Targeted
tests are not a release gate substitute: a fresh full build, all source
and runtime audits, two complete browser-inclusive PostgreSQL pilots and
review are required before publication or any deployment digest change.
This is diagnostic instrumentation, not a proven readiness-cause fix.
