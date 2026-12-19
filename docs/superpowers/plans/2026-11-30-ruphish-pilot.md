# Ruphish source pilot implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Einen reparierten, gepinnten Ruphish-Quellbuild lokal mit PostgreSQL, isolierten Funktionstests und belegter Scanabdeckung vorbereiten.

**Architecture:** Build und Pilot laufen ausschließlich lokal in Podman.
Die spätere Zieldatenbank ist CNPG/PostgreSQL, im Pilot ein frischer
PostgreSQL-18-Container. Kein App-Overlay und keine Registry-Publikation.

**Tech Stack:** Rust 1.99.1, Node 26.8.1, Trunk 0.21.14, Podman,
PostgreSQL 18, Cargo/npm-Advisoryprüfungen, Trivy, Python-stdlib-Testharness.

**Spec:** `docs/superpowers/specs/2026-11-30-ruphish-pilot-design.md`

## Global constraints

- Quellcommit `9a78628196533f7e09301a16f8133f4e9b73b3ca`; alle Image-Inputs per Digest.
- Keine Registry-Veröffentlichung, Clusterbefehle, App-Overlays oder Live-Secrets.
- Keine echten Empfänger, externen Mails, DNS-/Domain-/produktiven Zertifikatsänderungen.
- GoPhish-Branch und PR #529 unverändert lassen; keine Datenmigration.
- Isolation: internes Testnetz ohne externes DNS/Default-Route, keine Hostports.
- Kein Prune; nur UUID-gelabelte eigene Laufressourcen gezielt bereinigen.
- Scanabdeckung für Cargo, beide npm-Projekte und Runtime getrennt belegen.

## Review focus

1. Erfolgreicher OS-Image-Scan darf fehlende Rust-/Browserprüfung nicht verdecken.
2. App-Neustart darf nicht heimlich eine neue SQLite-DB statt PostgreSQL nutzen.
3. TLS-/Credentialfehler müssen fehlschlagen statt ungesichert weiterzulaufen.
4. Fehler/Wiederholung dürfen weder alte Belege als neuen Erfolg ausgeben
   noch Ressourcen anderer Aufgaben bereinigen.
5. Login ohne wirklich erzwungenen Passwortwechsel und scheinbare Klickmessung
   durch Öffnungspixel dürfen die Funktionsabnahme nicht erfüllen.

---

## Dateistruktur

- `images/ruphish/source-ref.txt`, `inputs.json`: Source und Builder-/DB-Pins.
- `images/ruphish/Containerfile`: UI-/Native-Build und separate Runtime-Stufe.
- `images/ruphish/check_reports.py`, `test_check_reports.py`:
  normalisierte Scanabdeckung, Fehler- und Severity-Gate.
- `images/ruphish/pilot_contract.py`, `test_pilot_contract.py`:
  echte Auth-/Klick-/Persistenz-/TLS-/Restore-Prüfung, gezielte Fehlerfälle.
- `scripts/ops/build-ruphish-pilot.sh`: lokaler Sourcebuild/Artefaktexport.
- `scripts/ops/test-ruphish-pilot.sh`: isolierte PostgreSQL-/App-Laufressourcen.
- `justfile`: `ruphish-build OUTPUT_DIRECTORY`,
  `ruphish-pilot OUTPUT_DIRECTORY`; leichte Unit-Tests in `just test`.
- `docs/runbooks/ruphish-pilot.md`, `docs/PRODUCTION-READINESS.md`:
  Nachbau, tatsächliche Ergebnisse, offene kellerIO-Gates.

### Task 1: Gepinnter UI-/Native-Build und vollständiges Scan-Gate

**Interfaces:** Produziert lokales Runtime-Image `localhost/ruphish-pilot:git-9a7862819653`,
Docker-/OCI-Archive und `artifact.json` mit `source_commit`, Input-Digests,
lokaler Image-ID, lokalem Manifestdigest, `published: false` und Scanreferenzen.
Task 2 akzeptiert nur dieses vollständig geprüfte Artefakt.

- [ ] Sicherheitsrelevante Source-/Build-Verträge aus der Spec gegen den
  exakt gepinnten Checkout verifizieren. `git fetch`/Checkout nur zum SHA;
  Source-/Dependency-Caches außerhalb des Repo-Arbeitsbaums halten.
- [ ] Zuerst `test_check_reports.py` schreiben und RED beobachten:
  `check_reports(bundle: dict) -> list[str]` weist fehlende Berichte,
  falschen Source-/Artefaktbezug, kaputtes JSON, Cargo-/npm-Fehler,
  HIGH/CRITICAL und fehlende Cargo-/beide-npm-/OS-Abdeckung zurück.
  Ein lediglich vorhandener erfolgreicher OS-Report muss fehlschlagen.
- [ ] Build-Inputs aus der Spec nach `inputs.json` übernehmen, Runtime-Basis
  frisch per Digest auflösen und OS-Paketversionen erfassen.
  Rust-/Node-/Trunk-Werkzeuge nur in Containerstufen installieren.
- [ ] Upstream-Lockfiles unverändert verwenden. Netzwerk nur beim Fetch
  von Source/Toolchain/Dependencies, danach gesperrt kompilieren.
  Frontend mit `npm ci --prefix crates/ruphish-ui/web` und
  `trunk build --release --locked` bauen; tatsächliches `dist/admin` mit
  `node --test crates/ruphish-ui/web/tests/ui-interactions.artifact.mjs` prüfen.
- [ ] Native Tests nach Upstream-Vertrag:
  `cargo test --release --workspace --exclude ruphish-ui
  --features ruphish/embedded-assets --locked`;
  Binary mit `cargo build -p ruphish --release --features embedded-assets --locked`.
  Eigene Source-Patches sind nicht vorab autorisiert; bei notwendiger
  Abweichung Ursache, Regressionstest und kleinste Änderung dokumentieren.
- [ ] Runtime nach Upstream-Dateivertrag bauen: Binary mit eingebetteter UI,
  Lizenz/Third-party notices, Healthscript, erforderliche Libraries und CA-Store;
  UID/GID 10001, kein Bootstrap-Secret im Image.
- [ ] `cargo deny check advisories` (Toolversion 0.19.9) sowie npm-Audits für
  Root und UI mit Exitcodes und vollständigen maschinenlesbaren Berichten
  erfassen. Vorhandene Upstream-Ausnahmen/vendor-Patches einzeln dokumentieren,
  keine neuen pauschalen Ignores. Runtime als Docker-Archiv exportieren und
  mit Trivy scannen; Cargo.lock/npm-Lockfiles separat zuordnen.
- [ ] `check_reports()` implementieren und GREEN prüfen. Leichte Tests mit
  `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s images/ruphish`
  ausführen. Der Parser muss eine Report-Erzeugungsstörung von
  „Vulnerabilitäten gefunden“ unterscheiden und darf fehlende Scans nicht
  als leere Befundliste interpretieren.
- [ ] `ruphish-build` implementieren: frischer temporärer Ergebnispfad,
  erst nach allen Gates belegte Artefakte ins angegebene Ausgabeverzeichnis
  übernehmen. Zweiter Lauf am gleichen Ziel und kontrolliert fehlender
  Scan müssen alte erfolgreiche Belege erhalten, aber keinen neuen Erfolg melden.
- [ ] Tatsächlichen Build aus sauberem Source-Kontext ausführen, Reportabdeckung,
  Source/Artefaktidentität und Severity-Zusammenfassung lesen. Nicht bestanden
  heißt blockiert, nicht „scan-frei“. Branch prüfen und eigene Dateien committen.

### Task 2: Isolierter PostgreSQL-Pilot, Restore und Ergebnisbericht

**Interfaces:** Konsumiert `artifact.json` und lokales Image aus Task 1.
Produziert wiederholbare Laufzeitbelege ausschließlich mit Wegwerfdaten,
keine CNPG-/Garage- oder Clusterfreigabe.

- [ ] `test_pilot_contract.py` zuerst schreiben. Fehlerfälle:
  ungeprüftes/falsches Artefakt wird vor Containerstart abgelehnt;
  fehlender Test schlägt fehl statt zu skippen; Abbruch/Timeout beendet
  nur eigene gelabelte Laufressourcen und hinterlässt keinen Erfolg.
- [ ] `test-ruphish-pilot.sh`/`pilot_contract.py` umsetzen: eindeutige Run-ID,
  nur temporäre Secretdateien mit Modus 0600 außerhalb Git, keine Credentials
  in CLI-Argumenten/Logs/Reports, PostgreSQL-/App-Container auf internem Netz
  ohne externes DNS und ohne Hostports. Test-Harness darf den App-Netznamespace
  betreten, damit `127.0.0.1:3333` ohne Außenfreigabe erreichbar ist.
- [ ] PostgreSQL mit dedizierter App-Rolle, UTF8 und SCRAM initialisieren.
  Nur lokale CA-/SAN-Testfixture, `verify_identity`, `password_env`.
  Tests `test_wrong_db_password_fails_closed`,
  `test_wrong_ca_fails_closed`, `test_wrong_hostname_fails_closed` müssen
  Readiness verhindern und dürfen keine alternative SQLite-DB erzeugen.
- [ ] App unter read-only Rootfs, nonroot, cap-drop, no-new-privileges,
  begrenzten Ressourcen und `/tmp`-tmpfs starten; Health und Readiness prüfen.
  Fehlende DB-Schreibrechte zusätzlich durch tatsächliches Anlegen einer
  synthetischen Ressource erkennen, nicht nur durch Health-200.
- [ ] Echter HTTP-Vertrag: `/auth/session` → CSRF,
  `/auth/login` → Bootstrap-Login, Passwortwechselpflicht und abgewiesene
  geschützte Schreibaktion vor Reset prüfen; danach `/auth/password/reset`.
  Fehlender Token/fremde Origin müssen scheitern, API ohne Key ebenfalls.
  In gesammelten App-Logs dürfen weder DB- noch Bootstrap-/neues Passwort vorkommen.
- [ ] `test_click_only_events_without_mailer`: ausschließlich synthetische
  Kampagne, formularfreie Seite, Opening-Tracking aus und Mailer aus.
  Persönliche Links über den dokumentierten API-Vertrag ermitteln,
  Klick selbst auslösen; Export muss passende synthetische Empfängerreferenz
  und UTC-Zeit enthalten. Kein Versandprofil mit echtem Ziel und kein externer
  SMTP-Transport. Ein möglicher Scannerabruf wird nicht als Mensch klassifiziert.
- [ ] `test_replacement_preserves_postgres_state`: geänderter Adminzugang,
  Marker und Ereignisse müssen nach SIGTERM (Exit 0, maximal 30 s) und
  tatsächlicher App-Containerersetzung gegen dieselbe DB erhalten bleiben.
- [ ] `test_restore_into_new_database`: konsistenter `pg_dump` im festen
  PostgreSQL-Image; Restore in neue isolierte DB, nie in die Quelle.
  App gleicher Version mit Restore-DB starten, Login/Marker/Ereignisse prüfen.
  Falsche Zugangsdaten und Netzfreigaben werden nicht zur Fehlerumgehung gelockert.
- [ ] Zwei vollständige Pilotläufe und einen kontrollierten Abbruch ausführen,
  Ressourcenverbrauch und Ergebnisse protokollieren; eigene Laufressourcen
  gezielt bereinigen, keine Container-/Volume-/Netz-Prunes.
- [ ] Runbook/Readiness ergänzen: beobachtete Source/Artefaktidentitäten,
  Befunde, Einschränkungen und offene Cluster-/Backup-/Rollout-Freigaben.
  `nix develop --command just validate` und unabhängiges Whole-branch-Review.
  Nur eigene Dateien committen; weder Image pushen noch Cluster/PR #529 ändern.

## Selbstprüfung und Handoff

Beide Tasks decken die freigegebene lokale Phase ab. Abnahmefälle aus der
Spec sind Task 1 (Build/Scans/Wiederholung) bzw. Task 2
(Auth/TLS/Klick/Persistenz/Restore/Abbruch) zugeordnet. Native-Ausführung in
dieser Sitzung bleibt die bisher gewählte Methode; vor Implementierung
diesen konkreten Plan bestätigen lassen.
