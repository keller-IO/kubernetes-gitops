# RuPhish Storage Phases Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bei fehlgeschlagenen Readiness-Probes Pool-Akquise und SQL-Ausführung im realen PostgreSQL-App-Pool unterscheiden.

**Architecture:** Ein pro Probe erzeugter Diagnosezustand bleibt nach Timeout/Abbruch auslesbar. Der PostgreSQL-Adapter markiert Akquise und SQL; Service/HTTP geben ausschließlich feste Phasen, monotone Zeiten und Pool-Zahlen in bestehenden Fehler-Logs aus.

**Tech Stack:** Rust, async-trait, Tokio, SQLx, tracing; bestehender SHA256-gepinnter Sourcepatch-/Podman-/PostgreSQL-Browser-Pilot.

**Spec:** [Freigegebenes Kurzdesign](../specs/2026-12-21-ruphish-storage-phases-design.md).

## Global Constraints

- Incident `ruphish-prod-abnahme`; Source `9a78628196533f7e09301a16f8133f4e9b73b3ca`.
- Timeout bleibt **eine Sekunde einschließlich Pool-Akquise**.
- Keine neuen Dependencies, Lockfile-Updates, Advisory-Ausnahmen oder aktiven Readiness-Poller.
- Keine Credentials, DSNs, SQL-Fehlertexte, Querytexte oder Empfängerdaten in Logs.
- Kein vollständiger lokaler Build bei 3,8 GiB freiem Speicher; Buildhost zunächst nicht erreichbar.
- Bestehende Belege/Tags/Secrets nicht überschreiben; ArgoCD-Rollout erst nach grünen Gates und Freigabe.

## Review Focus

- Abbruch während Pool-Akquise oder SQL: Diagnosezustand auslesbar, Permit anschließend wieder frei.
- Fakes oder andere Provider ohne Phasendiagnose: Grundcodes und HTTP-Vertrag bleiben kompatibel.
- Shutdown während I/O: kein später Erfolg darf Drain rückgängig machen.
- Dynamische Storagefehler: keinerlei sensitive Texte oder zusätzliche Log-Felder.
- Pool-Momentaufnahme: keine Behauptung, sie beweise die Ursache oder tatsächliche Permit-Verfügbarkeit.

## Vorbereitung / Baseline

- [x] Isolierten Worktree von aktuellem `origin/main` anlegen; `agents-setup` ausführen.
- [x] Alt-Worktree samt uncommittierten Nutzeränderungen unverändert lassen.
- [x] Relevante Regeln, Sourcepatch-Provenienz und bestehende Readiness-Diagnose lesen.
- [x] Baseline: `nix develop --command env PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s images/ruphish -p 'test_*.py'`: **47/47 PASS**.
- [x] Build-Preflight: lokal 3,8 GiB frei; SSH zu `hcf.zeuthen.desy.de` mit Timeout fehlgeschlagen.
- [x] Planprüfung und Ausführungsmodus durch Ingo bestätigen lassen: inline genehmigt.

### Task 1: Phasendiagnose und Provenienz

**Files:**
- Create: `images/ruphish/patches/0007-storage-phase-diagnostics.patch`.
- Modify: `images/ruphish/inputs.json`, `images/ruphish/patches/README.md`.
- Modify: `images/ruphish/test_source_patches.py`, `images/ruphish/test_check_reports.py`.
- Modify: `images/ruphish/source_patches.py` (belegter geordneter Preflight-Fix).
- Im reproduzierten, separaten Sourcecheckout: `crates/ruphish-application/src/health.rs`,
  `crates/ruphish-adapters/src/database/health.rs`, `crates/ruphish-http/src/health.rs`.
- Modify: `docs/PRODUCTION-READINESS.md`, `docs/runbooks/ruphish-cluster-acceptance.md`.

**Interfaces:**
- Consumes: `Storage::check(&self) -> Result<(), Error>`, `Service::probe() -> ReadinessReport`.
- Produces: `StoragePhase::{Unclassified, PoolAcquire, SqlQuery}`;
  `PoolSnapshot { size: u32, idle: usize }`.
- `StorageDiagnostics::new()`, `begin_pool_acquire()`, `begin_sql_query()`,
  `snapshot() -> StorageTimings`; interne atomare Zustandsdaten und Tokio-`Instant`.
- `StorageTimings { phase: StoragePhase, acquire_elapsed: Option<Duration>,
  sql_elapsed: Option<Duration> }`.
- Additive Storage-Methoden:
  `async check_with_diagnostics(&self, diagnostics: &StorageDiagnostics) -> Result<(), Error>`
  mit kompatiblem Default über `check()`;
  `pool_snapshot(&self) -> Option<PoolSnapshot>` mit Default `None`.
- `ReadinessReport` ergänzt `storage: StorageTimings` und `pool: Option<PoolSnapshot>`.
- Neue erlaubte Log-Felder: `storage_phase`, `acquire_ms`, `sql_ms`,
  `pool_size`, `pool_idle`; nur feste Kategorien/Zahlen bzw. fehlende optionale Werte.

- [x] Im exakten gepatchten Source neue kontrollierte Tokio-Tests zuerst ergänzen:
  `probe_reports_pool_acquire_timeout` (1 s, Phase PoolAcquire, keine SQL-Dauer),
  `probe_reports_sql_timeout` (Akquise 200 ms, SQL 800 ms, Gesamtdeadline 1 s),
  `probe_phase_state_is_local_and_permit_released` (Abbruch, nächste Probe unabhängig),
  `probe_optional_diagnostics_preserve_other_storage` (unveränderte Fakes/Provider).
- [x] RED ausführen und fehlende Phasendiagnose als tatsächlichen Testfehler festhalten:
  `cargo test -p ruphish-http health --locked`.
  Source ausschließlich in eigener Arbeitskopie bearbeiten, nicht im bisherigen Evidenzcheckout.
- [x] Diagnosezustand/Defaults ergänzen; PostgreSQL erst denselben Pool akquirieren,
  dann dieselbe Query über diese Verbindung ausführen. Kein zusätzlicher Poller,
  kein zusätzlicher Pool und keine zusätzliche Query. Abbruchpfade nicht verschlucken.
- [x] HTTP-Fehlerlogs erweitern; `failure_log_excludes_storage_text` um genaue Feld-Allowlist,
  Provider-Fallback und Ausschluss dynamischer Error-Texte erweitern. Bestehende
  Deadline-/Overlap-/Drain-/HTTP-Vertragstests unverändert oder streng additiv behalten.
- [x] GREEN: gezielte Tests plus Adapter-Health-Tests ausführen:
  `cargo test -p ruphish-http health --locked`;
  `cargo test -p ruphish-adapters health --locked`.
  Ignorierte PostgreSQL-Tests nicht als bestanden zählen; realer Provider zusätzlich im Pilot.
- [x] Neuen Patch nach 0006 erzeugen, SHA256 pinnen und echten Patch-Replay prüfen.
  Scope-Test auf die drei Health-Quelldateien begrenzen; Lockfiles/Dependencies dürfen nicht ändern.
- [x] `test_previous_build_without_storage_phase_diagnostics_cannot_pass_source_gate`
  zuerst RED, dann mit gepinntem Patch GREEN: Belege des bisherigen Images dürfen nicht passieren.
- [x] Ruphish-Python-Baseline erneut ausführen; unabhängigen Patch-/Semantikreview einholen.
- [x] Readiness und Runbook um tatsächliche 21.12.-Belege und ausdrücklich offene Ursache ergänzen.
  Keine privaten Werte, neuen Diagnosepasswörter oder bisherigen Klartext-Render übernehmen.
- [x] Task committen: `feat(ruphish): classify storage probe phases without changing deadline`.

### Task 2: Vollständige Artefakt-Gates und PR

**Files:**
- Modify erst nach bestandenen Gates: `apps/base/ruphish/deployment.yaml`,
  Readiness/Runbook sowie dieser Plan.
- Persistente Build-/Pilotberichte unter `~/ruphish-evidence/`, nicht im Repository oder tmpfs.

**Interfaces:**
- Consumes: gehashter Patch 0007, aktuelles `artifact.json` mit exakter Patchprovenienz.
- Produces: vollständig geprüftes neues OCI-Artefakt, zwei Pilotberichte,
  neues unveränderliches Registry-Tag/Digest und reviewbarer PR.

- [x] Buildhost-Erreichbarkeit, persistenten freien Platz (mindestens 20 GiB),
  rootless Podman und Ressourcengrenzen vor Buildstart bestätigen.
  Ohne geeigneten Host/Platz Build und Digeständerung blockiert lassen.
- [x] Bestehenden Sourcebuild starten:
  `nix develop --command just ruphish-build <neues-persistentes-buildverzeichnis>`.
  Cargo/npm-/Runtime-Gates und vollständige Rust-/UI-Tests müssen bestehen.
  Neue Advisory- oder Yank-Blocker melden; keine ungefragten Dependency-Updates.
- [x] Browserwerkzeug-Provenienz prüfen; zwei getrennte vollständige Piloten:
  `nix develop --command just ruphish-pilot <neues-pilotverzeichnis> <artifact.json> <browser-tools.json>`.
  Je alle Pflichtfälle/Browser-Schritte, CSV-Korrelation und vollständiges eigenes Cleanup verlangen.
- [x] Artefakt/Quellabweichungen und Gate-Belege unabhängig reviewen.
- [x] Erst dann freigegebene Veröffentlichung unter neuem Tag, Digestvergleich,
  Deployment-Digest aktualisieren. Nicht veröffentlichen/rollen, falls Scope oder Freigabe unklar.
  Getan 21.12.: Tag `git-9a7862819653-phase-60f0f8b61715`, Digest
  `6f436987…` über Tag und Digest-Pull verifiziert; Pin aktualisiert.
- [x] Gerenderten Image-/Ressourcen-/Security-Vertrag ohne Secret-Ausgabe prüfen;
  keine direkte Ausgabe eines produktiv entschlüsselnden `scripts/render.sh`.
  Getan 21.12.: Ruphish-Overlay mit synthetischen SOPS-Payloads gerendert:
  13 Ressourcen, nur neuer Digest, alter Digest abwesend.
- [x] `nix develop --command just validate`, finales Whole-Branch-Review, PR erstellen.
  Getan 21.12.: Validate EXIT 0 auf dem committeten Stand (Head `5614db3`),
  Whole-Branch-Review ohne Funde, PR #595 erstellt und per Merge-Queue nach
  grüner CI gemerged (14:42:25Z).
- [x] Ergebnis mit belegten Gates und verbleibenden Live-Risiken melden.
  Getan 21.12.: Rollout (Pod auf Digest `6f436987…`, Ready 200 intern),
  Switchover PASS (16 s, `pool_acquire`-Erholung ohne App-Neustart,
  Datenerhalt belegt) und Hubble-Nachweis PASS (234 Flüsse sämtlich
  FORWARDED, null Drops im Namespace); dokumentiert in Runbook und
  Readiness-Timeline. Verbleibend: Tagesbackup auf neuer Primary
  (22.12. 02:40Z), Readiness-Ursache `storage_timeout` weiter beobachten.
  Kein Readiness-/Produktions-PASS aus dem Diagnose-Image abgeleitet.

## Plan-Selbstprüfung

Spec-Abdeckung, Phasen-/Typnamen, Review-Fokus und Gate-Reihenfolge geprüft.
Alle fünf Review-Fokus-Punkte sind in Task 1 durch Tests oder explizite
Begrenzung der Pool-Momentaufnahme berücksichtigt. Task 2 ist ohne geeigneten
Buildhost blockiert. Ein späterer Ursachenfix ist nicht Teil dieses Diagnoseplans.

## Ausführungsstand 21.12.2026

Sourcepatch und Harness-Fix implementiert. RED→GREEN für Phaseninterface,
geschlossenen echten PostgreSQL-Pool, alte Artefaktprovenienz und
überlappende Patchfolge beobachtet. 16 Health-Tests plus 2 Adapter-Health-Tests,
anschließend die vollständigen Tests der drei betroffenen Crates:
225 bestanden, 69 ignoriert (nicht als bestanden gezählt). 51 Ruphish-Python-
Tests und `nix develop --command just validate` bestanden. Pinned rustfmt
auf den drei geänderten Rust-Dateien ausgeführt.

Unabhängiger Gesamt-/Semantikreview ohne Critical-, Important- oder
belastbare Minor-Funde. Reale PostgreSQL-Cancellation unter Fehlerlast und
Release-Reife bleiben durch ausstehende volle Piloten/Artefakt-Gates offen.
Task 2: Nach anfänglichem Platzblocker ergab eine erneute lokale Prüfung
35 GiB freien persistenten Speicher. Vollständiger Build durchgeführt:
407 Rust-/118 UI-Tests bestanden, 74 Rust-Tests ignoriert. Runtime-HIGH
CVE-2026-136270 blockierte den ersten Kandidaten. Genehmigte Korrektur
ausschließlich vier glibc-Pakete `2.44-r31` → `2.44-r34`, echter Runner-
Regressionstest RED→GREEN, Python-Suite jetzt 52 PASS.

Korrigierter Build: unveränderte Quell-/Testlayer identitätsgebunden aus
Cache wiederverwendet; Source-Audits erneut grün, Runtime 43 Pakete/null
Befunde. Exakt vier Paketänderungen unabhängig geprüft. Zwei vollständige
Piloten (#2/#3) je 10/10 und 11 Browser-Schritte bestanden, Cleanup/null
externe Sends. Paralleler Pilot #1 mit gemeinsamem privaten SELinux-Mount
fehlgeschlagen und nicht mitgezählt; #3 danach seriell bestanden.

Artefakt-/Runtime-/Pilotreview ohne Funde. OCI-Digest
`sha256:6f436987c8f0cafb5c79b1b2fe4fe50fd3cd350240cc41f46f81e545b6dbf78d`.

Release-Schritt 21.12.: Mit ausdrücklicher Freigabe (Veröffentlichung, PR,
GitOps-Rollout nach grüner CI/Review, kontrollierter Switchover mit
Datenerhalt-/Recovery-Prüfung, lesender Hubble-Nachweis; kein SMTP, keine
echten Empfänger) unter neuem Tag
`git-9a7862819653-phase-60f0f8b61715` veröffentlicht (Tag-Preflight abwesend,
`--preserve-digests`); Digest über Tag und Digest-Pull verifiziert.
Deployment-Pin auf Tag + Digest aktualisiert; gerendertes Overlay:
13 Ressourcen, nur neuer Digest. **Merge ist der Rollout** (Recreate, kurze
interne Unterbrechung). Post-Rollout-Prüfung, Switchover und Hubble-Nachweis
bleiben separate Abnahmeschritte; dies ist keine pauschale
Produktionsfreigabe.

Abnahmeergebnis 21.12. (nach Merge): Rollout vollzogen (Pod
`ruphish-6f94785847-h92zt`, Readiness 200 in 8,4 ms intern). Switchover
`ruphish-pg-1 → ruphish-pg-2` PASS in 16 s; kein App-Pod-Neustart, ein
Readiness-503 klassifiziert als `pool_acquire` (4 ms) mit Erholung,
Datenerhalt per Read-only-SQL, WAL-Archivierung fortgesetzt. Hubble
read-only PASS: 234 Flüsse sämtlich FORWARDED, Egress nur kube-dns:53,
null Drops mit `ruphish`-Beteiligung (Drop-Reporting aktiv belegt).
Belege: `~/ruphish-evidence/20261221T145212Z-cnpg-switchover-acceptance.json`
und `~/ruphish-evidence/20261221T153100Z-hubble-acceptance/`. Offen:
Tagesbackup auf neuer Primary (22.12. 02:40Z) sowie die weiter
beobachtete `storage_timeout`-Ursache.
