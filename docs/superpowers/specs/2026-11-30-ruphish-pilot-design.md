# Ruphish — freigegebener lokaler Pilot

## Ziel und Freigabe

Ingo hat am 30.11.2026 Ruphish als Zielplattform statt GoPhish und einen
internen Pilot mit **gepinntem Quellbuild** bestätigt. PostgreSQL ist die
frische Zieldatenbank; der spätere Clusterbetrieb soll CNPG nutzen.
Dieser Auftrag umfasst Vorbereitung und lokale Pilotprüfung, **keine**
Registry-Veröffentlichung und **keinen** Cluster-Rollout.

GoPhish bleibt unverändert als Rückfalloption auf `feat/gophish-internal`
und im Draft-PR https://github.com/keller-IO/kubernetes-gitops/pull/529.
Keine vorhandene GoPhish-Datenbank wird vorausgesetzt oder migriert.
Der Pilot hat ausschließlich synthetische Daten und eine formularfreie Seite.

## Ansätze und Entscheidung

- Altes Release `v0.1.0`: verworfen, weil die späteren Reparaturen aus PR #98
  darin fehlen. Am 30.11.2026 ist es weiterhin das neueste GitHub-Release.
- Auf neues Release warten: spart eigene Builds, aber ohne bekannten Termin.
- **Gepinnter reparierter Quellstand:** vom Nutzer für den Pilot gewählt.
  Zusätzliche Build-/Prüfverantwortung wird nicht als entfallene Arbeit verkauft.

## Konkrete Buildgrundlage

**Freigegebene Ergänzungen vom 02.12.2026:** Auf dem unten gepinnten Commit
werden ausschließlich die dokumentierten Root-npm-Patches für
`cross-spawn` 7.0.6 → 7.1.0 und den bestehenden ESLint-Override samt
Lockfile für `minimatch` 11.0.1 → 11.0.8 angewendet
([Details](../../../images/ruphish/patches/README.md)).
Sie beheben GHSA-ghv9-86vm-4v8m, GHSA-cf2h-pxjq-68xw und
GHSA-c859-jr93-m5j4 ohne neue Advisory-Ausnahme.
Patch-SHA256 und geänderte Lockfile-SHA256 gehören zur Artefaktidentität;
alle übrigen Lockfiles und der Quellcommit bleiben unverändert.

Quelle: `https://github.com/srothgan/ruphish.git`, Commit
`9a78628196533f7e09301a16f8133f4e9b73b3ca`.
GitHub-Compare bestätigt den Merge von PR #98
(`b4f2367a98fab784455c729c15c6dfbab183104b`) als Vorgänger.
Nicht vom unveröffentlichten Stand auf die Sicherheit eines Release-Images
schließen. Keine beweglichen Quellrefs oder automatische Modulupdates.

Geprüfte Ausgangswerte für Linux/amd64:

- Rust `1.99.1-bookworm`,
  `sha256:e6f2cff35d0f309acf8433b4f05878ed77092602c5065cc81801177da0bb3a9c`.
- Node `26.8.1-bookworm`,
  `sha256:9f94d34c787165dca03b74e5bf9c3bf90e8de79b19aa3d87fe1fa1694bf75c89`.
- Trunk `0.21.14`, Downloadprüfsumme aus dem exakt gepinnten Quellbaum.
- PostgreSQL `18-bookworm` (beobachtet: `18.7-1.pgdg12+5`),
  `sha256:e742a2668255221388004f3a42b6150a2103f5054ab3a4a93ae9e4f01e551c35`.

Die Builder-Tags sind zusätzlich durch Digest fixiert; dies ist kein Beleg
für bitidentische Image-Reproduktion. Runtime-Basis und aufgelöste
OS-Paketversionen muss der Implementierer ebenfalls erfassen und prüfen.
Build parallel höchstens zwei Cargo-Jobs, zunächst maximal 4 GiB Build-RAM;
bei Engpässen nicht stillschweigend die Hostlimits entfernen.

Build folgt dem geprüften Upstream-Vertrag:
`npm ci --prefix crates/ruphish-ui/web`, `trunk build --release --locked`,
UI-Artefakttest, dann
`cargo build -p ruphish --release --features embedded-assets --locked`.
Cargo.lock und npm-Lockfiles einschließlich der vendorten Upstream-Patches
bleiben erhalten. Keine eigenen Source-Patches ohne begründeten,
getesteten Befund. Kein globales Installieren von Rust/Node/Trunk.

## Lokale Laufzeit

Podman, keine Kubernetes-Ressourcen: frischer PostgreSQL-Container und
Ruphish-Container auf einem isolierten internen Testnetz **ohne Default-Route
und ohne externes DNS**. Keine veröffentlichten Hostports. Ein Test-Harness
tritt bei Bedarf dem Netzwerk-Namespace der App bei und erreicht dort Loopback.

- App UID/GID 10001, read-only Rootfs, alle Capabilities entfernt,
  `no-new-privileges`, begrenzte PID-/RAM-/CPU-Werte und beschreibbares `/tmp`.
- Admin ausschließlich `127.0.0.1:3333`, Phish-Listener ausschließlich im
  Test-Namespace erreichbar. Kein Ingress, keine öffentliche Adresse.
- `--disable-mailer`, keine IMAP-, Webhook- oder Versandprofile mit realem Ziel.
  Dieses Flag allein ist **keine** Egress-Sperre.
- Getrennte zufällige Testpasswörter für PostgreSQL-Rolle und Admin,
  Bootstrap über `GOPHISH_INITIAL_ADMIN_PASSWORD`; nichts davon im Log,
  Shell-Verlauf, Quellbaum oder Ergebnisreport.
- DB-Passwort via `password_env`, kein Superuser für die App. Für PostgreSQL
  dedizierte UTF8-DB und Rolle mit CONNECT/CREATE auf der eigenen DB.
- PostgreSQL-TLS mit `verify_identity` und ausschließlich lokaler
  Wegwerf-CA-Testfixture; keine Änderung produktiver Zertifikate, Truststores,
  DNS-Zonen oder ACME-Konfiguration.
- Alle Container/Volumes/Netze eindeutig pro Lauf benennen/labeln;
  nur eigene Laufressourcen gezielt bereinigen, niemals Prune.

## Abnahme

1. Quelle, Toolchain, Lockfiles, UI und tatsächliches Runtime-Artefakt
   nachvollziehbar verbinden. Eigener Build ist kein signiertes
   Upstream-Release und wird nicht so bezeichnet.
2. Cargo-Advisories und **beide** npm-Projekte separat prüfen; vollständiges
   Runtime-Image auf OS-/erkennbare Komponentenbefunde scannen.
   Ein Image-Scan ohne erkannte Rust-Binary-Abhängigkeiten ist kein sauberer
   Rust-Abhängigkeitsscan. Fehlende/ungültige Scans und nicht erklärte
   HIGH/CRITICAL-Befunde blockieren; keine neuen pauschalen CVE-Ignores.
3. Echte Authentifizierung über `/auth/session`, `/auth/login`,
   `/auth/password/reset`; Passwortwechselpflicht und Ablehnung unerlaubter
   Schreibzugriffe, fehlender Tokens und fremder Origins nachweisen.
4. Health/Readiness, SIGTERM, App-Containerersetzung und Passwort-/Datenpersistenz
   gegen PostgreSQL testen. Falsche DB-Credentials oder falsche CA/Identität
   müssen scheitern statt auf SQLite/unsicheres TLS zurückzufallen.
5. Synthetische Klick-only-Kampagne mit deaktiviertem Öffnungstracking und
   deaktiviertem Mailer; persönliche Links, zeitgestempelte Klicks und Export
   prüfen. Keine Mail an externe Empfänger und keine Passwort-/Formularerfassung.
6. Konsistenter lokaler `pg_dump`/Restore in eine **neue** isolierte DB,
   anschließend Login und synthetischen Marker/Kampagnendaten prüfen.
   Dies ist noch kein CNPG-/Garage-Backupnachweis.
7. Wiederholung mit frischen Laufressourcen sowie sicherer Abbruch:
   keine stale Erfolgsdatei, keine fremden Container/Volumes löschen,
   bestehende Testbelege nicht bei einem Fehler überschreiben.

## Ergebnisse und Grenzen

Lokales Runtime-Image, Source-/Toolchain-/Artefaktidentität, Scanreports,
Testzusammenfassung, Wiederholungsbefehl und gemessene Ressourcenwerte.
Keine Klartext-Secrets oder echten Empfänger in Artefakten.
`just validate` und ein unabhängiges Review vor Abschluss der Implementierung.

Unabhängig vom Pilot offen: Browser-E2E über bloßen Assetabruf hinaus,
CNPG/Garage-Backup/Restore und Löschfrist, tatsächliche Cluster-Netzwerkisolation,
Registry-Push, Review/Merge/Rollout. Öffentliche Landingpage, Domain/DNS,
produktive Zertifikate, SMTP und Dezember-Kampagne bleiben separat freizugeben.
Bei nicht rechtzeitig bestandenem Pilot keine Sicherheit wegen Termindruck
überspringen. Nicht eigenmächtig den GoPhish-PR schließen oder mergen.

## Primärquellen

- https://github.com/srothgan/ruphish/pull/98
- https://github.com/srothgan/ruphish/commit/9a78628196533f7e09301a16f8133f4e9b73b3ca
- Gepinnter Quellbaum: `Dockerfile`, `rust-toolchain.toml`, `Trunk.toml`,
  `.github/workflows/release.yml`, `.github/actions/toolchain/action.yml`,
  `.github/actions/trunk/action.yml`, `tests/acceptance/container.mjs`,
  `tests/acceptance/database-image.test.mjs`,
  `docs/administration/hosting-and-maintenance/databases/use-postgresql.md`.
