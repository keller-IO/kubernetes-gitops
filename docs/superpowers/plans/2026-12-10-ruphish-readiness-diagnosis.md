# Ruphish Readiness Diagnosis Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Readiness-503 auf einen belegten Fehlerpfad zurückführen und erst danach beheben oder ausdrücklich bewerten.

**Architecture:** Vorhandene Probe-/DB-/Node-Belege zuerst; bei fehlender Trennschärfe ein semantikerhaltender Source-Patch. Kein zusätzlicher Readiness-Poller.

**Tech Stack:** CNPG/PostgreSQL, kubelet events, Hubble, Rust/Tokio/tracing, vorhandener Ruphish-Quellbuild und Pilot.

**Spec:** [Incident-Entwurf](../specs/2026-12-10-ruphish-prod-abnahme-design.md).

## Global Constraints

- Incident `ruphish-prod-abnahme`; keine pauschale Timeout-Erhöhung.
- Keine SQL-Texte, Credentials oder Teilnehmerinhalte in Diagnostik.
- Source `9a78628196533f7e09301a16f8133f4e9b73b3ca` plus ausgewiesene Patches.
- Rebuild nur mit bestehenden Source-/Runtime-Gates; keine Advisory-Ausnahmen.
- Ohne belegte Ursache oder menschliche Risikoakzeptanz bleibt Punkt 3 OFFEN.

## Review Focus

- Health-Checks dürfen sich durch zusätzliche Monitoraufrufe nicht selbst stören.
- SQL-Momentaufnahme ohne Fehlerfenster darf keine Ursache „beweisen“.
- Diagnose darf 1-s-Deadline, Semaphore oder fail-closed Schema-Check nicht verändern.
- Feste Grundcodes und monotone Dauer dürfen keine Error-Strings/Secrets enthalten.
- Ein Neustart oder ein kurzes grünes Fenster darf keine Pool-/Langzeit-Abnahme ersetzen.

### Task 1: Vorhandene Daten und Reproduktionsklasse

**Files:** Modify Cluster-Runbook; Create
`docs/learnings/ruphish-readiness-deadline.md` erst nach verifizierter Analyse.

**Interfaces:** Consumes Event-Zähler/Pod-UIDs und bestehende Probes; produces
ein UTC-korreliertes Fehlerfenster oder einen ausdrücklich begrenzten Befund.

- [ ] Aktuelle Argo-Revision, Pod-UID/Restart-Zähler, Event-count/first/last
  sowie Readiness-/Liveness-Konfiguration als Baseline speichern.
- [ ] Zusätzliche konfigurierte Health-Aufrufer ausschließen; echte
  kubelet-Probes nicht durch neue Probe-Schleifen ergänzen.
- [ ] Vorhandene DB-Wartezustände, Pool-Verbindungszahl, CNPG-/Node-/Storage-
  Belege mit UTC korrelieren. SQL nur READ ONLY, keine Querytexte/Secrets.
  Ein Fehlerfenster verwenden, nicht nur eine unauffällige Momentaufnahme.
- [ ] Hypothese und entscheidenden Gegenbeweis dokumentieren. Wenn Daten
  Semaphore/Deadline/Storagefehler nicht trennen, Task 2 durchführen.

### Task 2: Nur falls nötig, klassifizierende Diagnostik

**Files:** Create `images/ruphish/patches/0004-readiness-diagnostics.patch`;
Modify `images/ruphish/inputs.json`, Patch-README und passende Build-/Pilot-Tests;
Modify App-Digest erst nach erfolgreichen Gates.

**Interfaces:** Consumes unveränderte Readiness-Semantik; produces bei Fehlern
feste Grundcodes `not_serving`, `overlap`, `storage_error`, `storage_timeout`,
`draining` plus `elapsed_ms`, ohne öffentliche Response-Änderung.
Im Patch: `health::Service::probe(&self) -> ReadinessReport` (async),
`ReadinessReport { reason: ReadinessReason, elapsed: Duration }`,
Enum-Varianten Ready/NotServing/Overlap/StorageError/StorageTimeout/Draining.
`ready(&self) -> bool` bleibt als kompatibler Wrapper erhalten. Dauer über
`tokio::time::Instant`; der HTTP-Handler nutzt das Report-Ergebnis.

- [ ] Im gepinnten Upstream Tests zuerst schreiben: ready storage true,
  Storagefehler 503, Timeout nach 1 s, sofortiger Overlap-Fehler und
  draining fail-closed. Mit kontrollierter Tokio-Zeit/Storage-Fakes testen;
  vor Implementierung die fehlende Klassifizierung als RED beobachten.
  Namen: `probe_ready_storage`, `probe_storage_error`,
  `probe_one_second_deadline`, `probe_overlap_does_not_queue`,
  `probe_draining_never_becomes_ready`, `http_health_contract_unchanged`,
  `failure_log_excludes_storage_text`. Jeweils die passende Enum-Variante
  beziehungsweise unveränderte HTTP-Status/JSON/no-store assertieren.
  Tests im Patch unter `crates/ruphish-http/src/health.rs` nutzen dessen
  bereits vorhandene Tokio-test-util/async-trait/Tracing-Abhängigkeiten.
- [ ] Application-Service um ein klassifiziertes Probe-Ergebnis ergänzen;
  bool-`ready()` kompatibel behalten. HTTP-Handler loggt nur Fehler über
  vorhandenes tracing, ausschließlich statische Grundcodes und monotone Dauer.
  Keine neue Dependency nötig: tracing ist bereits HTTP-Abhängigkeit.
- [ ] GREEN: sämtliche neuen und bestehenden Rust-Tests; HTTP 200/503,
  JSON-Body und no-store unverändert. Log-Capture-Test schließt Secret- und
  dynamische Storage-Error-Texte aus.
  Gezielt im gepinnten Source-Checkout:
  `cargo test -p ruphish-http health --locked`; danach die vollständigen
  Tests über den bestehenden Sourcebuild, nicht nur den neuen Filter.
- [ ] Patch-Digest/Provenienz pinnen. Bestehenden Sourcebuild mit Cargo/npm/
  Runtime-Gates und vollständigem lokalen Pilot inklusive Browser ausführen.
- [ ] Diagnose-Patch lokal unabhängig reviewen und statisch validieren.
  Nur das vollständig geprüfte Artefakt unter einem neuen Tag veröffentlichen,
  nie den bisherigen Tag überschreiben; Registry-/Artefakt-Digest vergleichen.
  Registry-Zugriff aus Rotationspaket muss funktionieren.
- [ ] Neuen App-Digest im selben Source-/Rollout-PR pinnen, gerenderten
  Image-/Ressourcen-/Security-Vertrag prüfen, `just validate`, finales
  unabhängiges Review und PR/CI-Gates. Erst Merge rollt per GitOps aus.
- [ ] Vorhandene kubelet-Probes beobachten, Fehlergrund mit DB-/Node-Daten
  korrelieren. Kein erfolgreicher Diagnose-Rollout allein schließt Punkt 3.

### Task 3: Evidenzabhängiger Fix oder begründete Bewertung

**Files:** Nur die durch den Ursachenbefund betroffenen Quellen/Manifeste;
Update dieses Plans mit dem konkreten Reproduktionstest vor dem Fix.

**Interfaces:** Consumes beobachteter Fehlergrund; produces Regressionstest
und kleinster verifizierter Fix oder explizit menschlich akzeptierter Restbefund.

- [ ] Sobald der Fehlerpfad belegt ist, Hypothese, erwartete Wirkung und
  reproduzierenden RED-Test hier konkret ergänzen; keine geratenen Änderungen.
  Bei anderem Umfang als im Entwurf vor Umsetzung Rückfrage.
- [ ] Genau einen Ursachenfix durchführen, GREEN prüfen und vollständige
  Gates/Review wiederholen. Keine gebündelten Deadline-/Pool-/Storage-Experimente.
- [ ] 24 h nach Rollout bestehende Events, Ready-Transitions und Restarts
  beobachten; periodisches Wiedervorlegen per Automation statt Warte-Schleifen.
  Vorher/Nachher-Nenner, Beobachtungslücke und reale Auswirkungen offen nennen.
- [ ] Verbindlich volle Abdeckung nachweisen: kubelet-Probezähler pro
  Pod-UID oder vollständige klassifizierende Prozesslogs über das Fenster,
  stabile Pod-/Container-ID und Ready-/Restart-Belege. Bei Monitoring müssen
  alle 288 Fünf-Minuten-Buckets Daten enthalten; Counter-Resets und Log-
  Lücken auflösen. Fehlt diese Evidenz, bleibt Punkt 3 OFFEN, auch bei null
  sichtbaren Fehlern. Aggregierte/abgelaufene Events allein genügen nicht.
- [ ] Falls nur belastbare Bewertung möglich: Befund und Restrisiko dem
  Nutzer zur ausdrücklichen Entscheidung vorlegen, nicht selbst als PASS setzen.
- [ ] Readiness und operatives Runbook aktualisieren/kopieren. Bei neuem
  checkbarem Fehlermuster passende CI-Regression ergänzen.
