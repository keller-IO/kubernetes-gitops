# Ruphish: lokaler Quellbuild-Pilot

## Status und Grenzen

Der gepinnte Quellbuild ist am 02.12.2026 lokal bestanden, am 06.12.2026 erneut. **Noch keine
Rollout-Freigabe.** Der lokale PostgreSQL-Pilot bestand zweimal alle neun
Laufzeitprüfungen. Unabhängiges Branch-Review: keine kritischen oder wichtigen
Findings; lokaler Pilot-Umfang freigegeben, kein Merge ausgeführt.
Der erste vollständige Versuch scheiterte beim nativen Rust-Build an
`No space left on device`; am 30.11.2026 waren nur 2,7 GiB auf dem
Podman-/Root-Dateisystem frei. Zuvor bestanden Source-Abhängigkeitsgate
und 118 UI-Artefakttests. Native-Tests, Runtime-Scan und PostgreSQL-Abnahme
waren damit damals **nicht** nachgewiesen. Vor Wiederholung ausreichend
persistenten Speicher bereitstellen; `/tmp` ist hier RAM-backed tmpfs.
Am 01.12.2026 wurde nur der eindeutig diesem Lauf zugeordnete abgebrochene
Builder-Arbeitscontainer entfernt; danach waren 23 GiB frei. Der erneute
Build wurde vor der Kompilierung vom Abhängigkeitsgate gestoppt:
`cross-spawn` 7.0.6 im Root-ESLint-Tooling hat einen neu geprüften
CRITICAL-Befund [GHSA-ghv9-86vm-4v8m](https://github.com/advisories/GHSA-ghv9-86vm-4v8m).
Laut Advisory ist Windows betroffen, nicht dieser Linux-Build; das
strenge Severity-Gate wurde trotzdem nicht umgangen. Fix: 7.1.0.
Cargo-Prüfung bestand, UI-npm meldete keine Befunde. Am 02.12.2026 wurde
die gezielte Lockfile-Abweichung auf exakt 7.1.0 freigegeben und erfolgreich
angewendet ([dokumentierter Patch](../../images/ruphish/patches/README.md)).
Der neue Audit meldet keinen CRITICAL-Befund mehr, jedoch einen zusätzlichen
HIGH-Befund in `minimatch` 11.0.1 samt Weitergabe an ESLint/config-array:
[GHSA-cf2h-pxjq-68xw](https://github.com/advisories/GHSA-cf2h-pxjq-68xw).
Mit 11.0.8 werden dieser und
[GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4)
behoben. Die zusätzliche Anhebung des bestehenden ESLint-Overrides in
`package.json` samt Lockfile wurde am 02.12.2026 freigegeben und als
zweiter, separat gehashter Patch umgesetzt. Der neue Build mit beiden
Korrekturen bestand Quellprüfungen, UI-/Native-Tests und Image-Build.
Der Runtime-Scan blockierte jedoch mit 105 HIGH- und einem CRITICAL-Befund
in Debian-12-Paketen (32 unterschiedliche CVEs). Viele haben dort keine
verfügbare Korrektur. Ein kleineres, gepflegtes Wolfi-Runtime wird deshalb
mit derselben bereits getesteten Binary separat auf Kompatibilität und
vollständige Scanabdeckung geprüft: `--version` funktioniert als UID10001
unter read-only Rootfs ohne Netzwerk; Trivy erkennt 43 OS-Pakete und keine
Befunde. Die Build-Rezeptur nutzt nun die gepinnte Wolfi-Basis mit
revision-gepinntem curl, CA-Bundle und libgcc. Der vollständige frische
Quellbuild ist bestanden; keine CVE-Ausnahmen.
Die lokale funktionale Abnahme ist erfolgt; CNPG/Cluster bleiben ausgenommen.

Die Belege vom 02.12.2026 lagen unter `/tmp/opencode` (RAM-backed tmpfs)
und gingen beim Reboot verloren. Der Neubau am 06.12.2026 wurde zunächst
von zwei seither neuen Befunden blockiert: `cross-spawn` 7.1.0 ist von
[GHSA-w3gc-668g-rf8f](https://github.com/advisories/GHSA-w3gc-668g-rf8f)
(HIGH, nur Windows, Fix 7.1.1) betroffen, und `cargo deny` weist das
upstream gesperrte `pin-project-lite` 0.2.17 als gezogen (yanked) ab. Beide
gezielten Patches (7.1.2, 0.2.19) wurden am 06.12. freigegeben; danach bestand
der vollständige Neubau ohne Gate-Lockerung.

Aktuelles lokales Ergebnis (06.12.2026, nicht veröffentlicht):

- Image-ID: `sha256:18126f6920a975fa7be8d5005bc09de5f565f2fc5d7576da127b8a59904d271b`.
- OCI-Manifestdigest: `sha256:bb30b942917afffbac1f45349414f48de382f5f0ca8aac03a079ce8f28cbb1e6`.
- Cargo: Advisory-Prüfung ohne Diagnosen; 394 Rust-Tests bestanden, 74 ignoriert.
- Root-npm: 3 LOW (minimatch/ESLint-Tooling), keine höheren; UI-npm: 0;
  Runtime: 43 erkannte OS-Pakete, 0 Befunde.
- Belege: `~/ruphish-evidence/20261206-build2` (persistent; nie wieder in
  tmpfs-`/tmp`). OCI-Prüfsumme verifiziert.

Am 07.12.2026 nach Freigabe in die Registry geschoben (nicht signiert):
`registry.jit-creatives.de/jit/container-rebuilds/ruphish:git-9a7862819653@sha256:bb30b942917afffbac1f45349414f48de382f5f0ca8aac03a079ce8f28cbb1e6`.
Quelle war das geprüfte `ruphish.oci.tar` (Archiv-SHA256 erneut geprüft),
übertragen mit `skopeo copy --preserve-digests`; der Registry-Manifestdigest
ist identisch mit dem geprüften. Anmeldung per `glab`-Token über stdin,
danach `skopeo logout`. Ein Neubau wird nur mit neuem Pilotlauf geschoben.

Die Rezeptur entfernt WASM-Zwischenprodukte nach deren
Assettests und native Zwischenprodukte nach Test/Binary-Build, bevor die
Build-Layer gespeichert wird. Keine Tests oder Sicherheitsgates entfallen.
Keine Registry-Veröffentlichung, Kubernetes-Ressourcen, produktiven
Zertifikate, öffentlichen Ports oder echten Empfänger.
GoPhish auf `feat/gophish-internal` und Draft-PR #529 bleiben unverändert.

Verbindlicher Umfang:
[Design](../superpowers/specs/2026-11-30-ruphish-pilot-design.md),
[Plan](../superpowers/plans/2026-11-30-ruphish-pilot.md).

## Lokaler Build

Voraussetzungen: vorhandene rootless Podman-Umgebung, Git und Nix-Dev-Shell.
Mindestens 4 GiB für den Builder verfügbar halten; die Rezeptur begrenzt
den Build auf 4 GiB und zwei CPUs/Cargo-Jobs. Downloads benötigen Netzwerk;
Kompilierung und Native-/UI-Tests erfolgen ohne Netzwerk.

```bash
nix develop --command just ruphish-build ~/ruphish-evidence/DATUM-build
```

Pro Lauf ein neues, leeres Ausgabeverzeichnis auf persistentem Speicher
verwenden, nie unter `/tmp` (tmpfs). Bei knappem Platz alternativ auf
`hcf.zeuthen.desy.de` bauen. Vorhandene
Ergebnisverzeichnisse und Symlinks werden abgewiesen; ein fehlgeschlagener
Lauf ersetzt keine frühere erfolgreiche Abnahme.

Quelle und Input-Pins stehen in `images/ruphish/source-ref.txt` und
`images/ruphish/inputs.json`. Genehmigte Quellabweichungen sind
`patches/0001-cross-spawn-7.1.2.patch` und
`patches/0002-minimatch-11.0.8.patch` (gezielte Root-npm-Korrekturen) sowie
`patches/0003-pin-project-lite-0.2.19.patch` (einziger `Cargo.lock`-Eintrag).
Alle Patches werden per SHA256 geprüft und vor dem Build angewendet. Das
UI-Lockfile bleibt unverändert; keine dynamischen Dependency-Updates.
Die Laufzeitbasis ist per Digest fixiert, direkte Runtime-Pakete zusätzlich
per Paketrevision. Die transitive APK-Paketauflösung ist noch kein
bitidentischer Build. Installierte Runtime-Paketversionen liegen im Image
unter `/usr/share/ruphish-os-packages.txt`.

Der Build prüft zunächst Cargo-Advisories sowie beide npm-Projekte.
Danach folgen Web-/WASM-Build, Assettests, Native-Tests und Runtime-Build.
Trivy prüft das Runtime-Image einschließlich OS-Paketinventar.
Ein sauberer OS-Scan ersetzt **keine** Cargo-/npm-Prüfung.
Fehlende/kaputte Prüfungen oder HIGH/CRITICAL blockieren das Ergebnis.
Der vorige Quellbuild bestand 118 UI-Artefakttests und 394 Rust-Tests.
74 upstream-seitig ignorierte Rust-Tests zählen **nicht** als bestanden
(39 MySQL, 33 PostgreSQL, ein exakter Binary-Test, ein Messworkload);
insbesondere ersetzt dies die PostgreSQL-Pilotabnahme nicht.

Erst nach allen Gates entstehen im Ausgabeordner:

- `artifact.json`: Source-/Lockfile-/Imageidentität, vollständige
  Scanbezüge, angewendete Patches mit SHA256 und lokaler Manifestdigest;
  `published: false`.
- `source-patches.json`: Identität der tatsächlich angewendeten Quellabweichung.
- `cargo-deny.jsonl`, `cargo-deny.stdout`, `source-reports.json`,
  `npm_root.json`, `npm_ui.json`, `trivy.json`: Prüfbelege.
- `ruphish.docker.tar`: Trivy-kompatibles Docker-Archiv.
- `ruphish.oci.tar`, `archive.sha256`: lokales OCI-Artefakt mit Prüfsumme.

Zusätzlich existieren lokale Podman-Build-/Candidate-Images; diese werden
nicht gepusht. Kein `podman system prune` zur Bereinigung verwenden.
Alle Berichte lesen, insbesondere verbleibende niedrigere Befunde und
Cargo-Warnungen; ein bestandener Gate ist keine allgemeine Sicherheitszusage.

## PostgreSQL-Abnahme

Zweimal vollständig bestanden: isoliertes internes Netz ohne Hostports, verifiziertes
PostgreSQL-TLS mit Wegwerf-CA, dedizierte Nicht-Superuser-Rolle, Login und
erzwungener Passwortwechsel, CSRF-/Negativtests, synthetische Klicks bei
deaktiviertem Öffnungstracking/Mailer, SIGTERM/Containerersetzung und Restore
in eine neue DB. Kein SQLite-Fallback, keine externen Versandziele.

Nachbau mit dem verifizierten Artefakt und den Browser-Werkzeugen
(siehe [Browser-E2E](#browser-e2e)):

```bash
nix develop --command just ruphish-pilot \
  ~/ruphish-evidence/DATUM-pilot-N \
  ~/ruphish-evidence/20261206-build2/artifact.json \
  ~/ruphish-evidence/20261206-browser-tools/browser-tools.json
```

Bestandene Läufe am 02.12. (Belege verloren) und am 06.12. mit verschärfter
CSV-Prüfung: `~/ruphish-evidence/20261206-pilot-1/pilot.json` und
`...-2/pilot.json`, je 9/9 Fälle, keine verbleibenden gelabelten Ressourcen. Ein zusätzlicher echter SIGTERM-Timeout
lieferte nur `failure.json`, keinen Erfolgsbericht; die exakte Run-Label-
Inventur war danach für Container, Volumes und Netze leer. Eigene gelabelte
Ressourcen werden auch bei unterbrochener Registrierung erneut entdeckt;
die separate Cleanup-Abnahme bewahrt eine Volume mit fremdem Run-Label.

Gemessene App-cgroup-Spitzen: etwa 25–48 MiB bei 512 MiB Limit, 68–88 MiB
für die vom Browser bediente Instanz. Das sind synthetische Kleinstlastwerte,
**keine Produktionsdimensionierung**.

## Browser-E2E

Seit 06.12.2026 zehnter Pflichtfall `test_browser_admin_ui_flow`
([Plan](../superpowers/plans/2026-12-06-ruphish-browser-e2e.md)). Zweimal
bestanden: `~/ruphish-evidence/20261206-pilot-browser-1/pilot.json` und
`...-2/pilot.json`, je 10/10 Fälle und 11/11 Browser-Schritte.

Headless Chromium (Playwright 1.64.1 aus dem Upstream-Lockfile
`assets/website-demo`) läuft im Netz- **und** User-Namespace einer eigenen
App-Instanz mit frischer Datenbank: keine Hostports, keine Default-Route,
UID 10001, read-only, ohne Capabilities. Über die echte UI:

1. Bootstrap-Login landet beim Passwortwechsel; direkter Aufruf von
   `/campaigns` ebenfalls.
2. Neues Passwort setzen, danach Dashboard.
3. Domain, Gruppe mit `synthetic@example.test`, Template, formularfreie Seite
   und Versandprofil `127.0.0.1:9` anlegen.
4. Kampagnen-Assistent: Öffnungstracking ausdrücklich abwählen (UI-Standard
   ist **an**), Review zeigt „Not tracked“ und deaktivierten Mailer; Start.
5. Neuer Browser-Kontext: Bootstrap-Passwort abgewiesen, neues Passwort gilt.

Fehlschlag bei jedem Seitenfehler, Console-Error, CSP-Verstoß,
abgebrochenem Request, externem Request oder HTTP ≥ 400 außer dem
absichtlich falschen Login. Danach prüft das Harness unabhängig per API und
Datenbank: Bootstrap-Passwort ungültig, alle Objekte vorhanden,
`track_opens=false`, keine Sende-/Öffnungs-/Fehlerereignisse.

Werkzeug-Image einmalig vorbereiten (benötigt Netzwerk, etwa 2 GB):

```bash
nix develop --command just ruphish-browser-tools ~/ruphish-evidence/DATUM-browser-tools
```

Prüft den Upstream-Lockfile-Hash, baut aus dem per Digest gepinnten
Playwright-Image und gatet `npm audit` (HIGH/CRITICAL blockiert; Stand 06.12.:
0 Befunde). Der Trivy-Bericht des Ubuntu-24.04-Images wird nur erfasst,
nicht gegatet (Freigabe 06.12.: reines Testwerkzeug, nie ausgeliefert,
läuft nur isoliert mit Wegwerfdaten): 30 HIGH, 1068 MEDIUM, 64 LOW, 0 CRITICAL.
Belege: `~/ruphish-evidence/20261206-browser-tools`.

Die Selektoren nutzen Rollen und Labels der englischen UI; sie sind upstream
kein zugesicherter Vertrag und bei einem Versionswechsel zu prüfen.

### Versionsgebundener Restore

Ein normaler Full-DDL-`pg_restore` ist mit diesem Quellstand nicht als
wiederanlauffähig nachgewiesen: PostgreSQL formuliert fünf CHECK-Ausdrücke
semantisch gleich, aber anders; Ruphish vergleicht deren Text exakt.

Der bestandene Ablauf:

1. Konsistentes vollständiges `pg_dump -Fc` der Quelle sichern.
2. **Neue** isolierte Datenbank anlegen und Schema mit exakt derselben
   getesteten Ruphish-Binary erzeugen; Initialisierungs-App wieder beenden.
3. Ausschließlich die Tabellen dieser neuen Restore-DB leeren.
4. Daten, Sequenzstände und Migrationszeilen aus dem Archiv in einer
   Transaktion importieren. Trigger nur während dieses Imports deaktivieren.
5. Keine deaktivierten Trigger und identische Katalog-/Schema-Metadaten
   verlangen. Dann echter App-Start, Login mit geändertem Passwort,
   synthetischer Marker, Klick-Ereignis und CSV-Export.

Kein Patch oder Bypass der Ruphish-Schema-Prüfung, keine Änderungen an der
Quell-DB. Dieser konkrete Ablauf ist vor Versionswechsel/Cluster-Recovery
erneut abzunehmen. [Mechanismus und Regressionen](../learnings/ruphish-source-build-and-local-pilot.md).

CNPG-/Garage-Backups, Cluster-Netzwerkisolation, Registry-Push und Rollout
sind spätere, separat freizugebende Schritte.

## Review und verbleibende Grenzen

Der Review-Punkt zur CSV-Abnahme ist seit 06.12. geschlossen: Jeder per API
bewiesene Klick muss genau einer Exportzeile mit gleicher Event-ID,
Empfänger-ID, E-Mail, UTC-Zeit und Typ `Clicked Link` entsprechen; geprüft
nach Erstlauf, Containerersetzung und Restore.

Nicht als abgenommen dargestellt: andere Browser als Chromium, Klickpfad und
Ergebnisansicht im Browser (per API abgedeckt), ignorierte zusätzliche
Upstream-DB-Fixtures, bitidentische Rebuilds, andere Architekturen,
SIGKILL/Stromausfall und konkurrierende Schreiber desselben Ausgabeordners.
Pro Lauf genau einen Schreiber und einen neuen Ergebnisordner verwenden.
Auch die GoPhish-Rückfalloption wurde nicht erneut getestet.
Das Review hat die erhaltenen Build-/Laufzeit-/Validierungsbelege geprüft,
die langen Läufe aber nicht selbst wiederholt.
