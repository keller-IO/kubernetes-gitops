# Ruphish: Quellbuild ist mehr als ein sauberer Image-Scan

## Beobachtung (30.11.–02.12.2026)

`just ruphish-build OUTPUT_DIRECTORY` traf nacheinander auf unterschiedliche
Grenzen: volle persistente Podman-Ablage während Rust-Archivierung, neu
veröffentlichte npm-Advisories trotz unverändertem Lockfile und schließlich
105 HIGH-/einen CRITICAL-Befund in der Debian-12-Runtime.

Der abgebrochene eigene Buildah-Arbeitscontainer belegte noch etwa 18 GiB.
`/tmp` war hier RAM-backed tmpfs, kein zusätzlicher persistenter Datenträger.
Es wurden nur eindeutig diesem Lauf zugeordnete Ressourcen entfernt,
keine fremden Container/Images und kein globales Prune.

## Mechanismus und Korrektur

- Ein Quell-SHA pinnt den Code, nicht die zeitlich veränderliche
  Advisory-Datenbank. Freigegebene gezielte Root-npm-Patches werden deshalb
  mit SHA256 und der tatsächlich gescannten Lockfile-Identität dokumentiert.
  Sie sind keine stillen Updates und keine Advisory-Ausnahmen.
- Trivy erkannte im Rust-Runtime-Image keine sprachspezifischen Dateien.
  Ein sauberer OS-Scan allein beweist daher nichts über Cargo oder die
  eingebetteten Web-/WASM-Abhängigkeiten. Cargo und beide npm-Projekte
  benötigen eigenständige vollständige Prüfungen.
- Die damalige Debian-Runtime hatte zahlreiche aufgeschobene/unbehobene
  OS-Befunde. Ein pauschaler CVE-Ignore war keine Lösung. Die tatsächlich
  benötigten Shared Libraries wurden mit `ldd` ermittelt; dieselbe getestete
  Binary lief auf einer gepinnten Wolfi-Runtime mit vollständiger
  Paketdatenbank und ohne Scanbefunde. PostgreSQL-/TLS-Abnahme bleibt separat.
- Beim Pilot-Harness dürfen zusätzliche `name`-Felder aus
  `/api/campaigns/prepare` nicht als Create-Referenzen zurückgeschickt werden:
  nur `id` und String-`revision` übernehmen.
- Die minimale Runtime hat kein `ip`. Isolation wird direkt anhand von
  `/proc/net/route`, deaktiviertem IPv6/DNS im internen Netz und Resolver-
  Konfiguration geprüft, nicht durch blindes Nachinstallieren von Tools.
- Ein Signal kann zwischen Ressourcenerstellung und Registrierung eintreffen.
  Cleanup entdeckt deshalb die exakte Run-Label-Menge erneut und verifiziert
  jedes Label vor dem Entfernen. Fremde Run-Labels bleiben unberührt.

## Belege in tmpfs und alternde Pins (06.12.2026)

Alle Build-/Pilotbelege vom 02.12. lagen unter `/tmp/opencode`, also im RAM,
und waren nach einem Reboot weg. Das lokale Image existierte noch, aber ohne
`artifact.json` akzeptiert der Pilot es zu Recht nicht. Der Neubau vier Tage
später scheiterte an zwei inzwischen neuen Befunden in bereits gepatchten bzw.
unveränderten Pins (`cross-spawn` 7.1.0 HIGH, `pin-project-lite` 0.2.17
gezogen). Ein bestandener Build gilt also nur zum Prüfzeitpunkt; Belege
müssen persistent liegen, und ein Neubau braucht Zeit für neue Freigaben.

## Browser im App-Namespace (06.12.2026)

- Ein Container mit eigener `--userns keep-id:…`-Zuordnung kann nicht per
  `--network container:<app>` dem Netz einer App mit anderer Zuordnung
  beitreten: runc scheitert beim `sysfs`-Mount (`operation not permitted`).
  Der Browser teilt deshalb auch den User-Namespace (`--userns container:<app>`)
  und läuft als UID 10001, die auch die 0600-Secretdateien lesen darf.
- Ein im fremden Netz-Namespace hängender Container blockiert das Entfernen
  der App. Cleanup entfernt beigetretene Container daher zuerst.
- Chromium protokolliert jede HTTP-Antwort ≥ 400 zusätzlich als Console-Error.
  Erwartete Fehlantworten werden nur über `http_errors` mit Phase und Pfad
  zugelassen; die doppelte Console-Zeile wird ignoriert.
- Die Kampagnen-UI hat „Track email opens“ standardmäßig **an**. Der Fall wählt
  es ab und prüft das Ergebnis unabhängig per API.

## PostgreSQL-18-Restore: gleiche Bedeutung, andere CHECK-Darstellung

Ein normaler Full-DDL-Restore wurde von Ruphish als „Storage schema is
unsupported or inconsistent“ abgewiesen. Der Katalogvergleich zeigte
identische Spalten, Defaults, Indizes, Views, Migration-Prüfsummen und
Datenbankeinstellungen. Nur fünf CHECK-Definitionen änderten ihre
Darstellung: ein Cast des gesamten `varchar[]` zu `text[]` wurde beim
Deparse/Reparse zum Cast jedes Arrayelements. Ruphish vergleicht
`pg_get_constraintdef()` im Inventory jedoch exakt als Text.

Die lokale, versionsgebundene Wiederherstellung erzeugt daher das kanonische
Schema mit **derselben gepinnten Binary**, beendet diese Initialisierungs-App,
leert ausschließlich die Tabellen der frisch angelegten Restore-DB und lädt
Daten, Sequenzstände und Migrationszeilen aus dem konsistenten vollständigen
Archiv. Der Import ist eine Transaktion; nur während dieses Imports werden
Trigger in der neuen synthetischen DB deaktiviert. Danach werden null
deaktivierte Trigger, identische vollständige Schema-Katalogmetadaten und
ein echter Ruphish-Start samt Login/Marker/Klick/Export verlangt.

Das ist **keine** generelle Freigabe für beliebige Schema-Reparaturen,
abgeschaltete Validierung oder einen Restore in die Quelldatenbank. Ein
beliebiges Full-DDL-`pg_restore` ist mit diesem Quellstand nicht als
wiederanlauffähig nachgewiesen. Vor einem Versionswechsel oder CNPG/Garage-
Recovery muss der konkrete Ablauf erneut getestet werden.

## Checkbare Prävention

Die folgenden Regressionen sind Teil von `just test` und damit `just validate`:

- `test_clean_os_scan_alone_is_not_source_dependency_coverage` und
  `test_rejects_each_missing_report`: kein Erfolg durch fehlende Cargo/npm-
  oder OS-Abdeckung.
- `test_patch_provenance_must_match_approved_build_inputs` und
  `test_tampered_patch_is_rejected_before_source_changes`: kein verdeckter
  Quellpatch.
- `test_nonempty_destination_is_preserved_and_rejected_before_fetch`:
  alte Belege nicht durch einen fehlgeschlagenen neuen Lauf ersetzen.
- `test_browser_report_requires_every_step_and_no_browser_errors` und
  `test_browser_tools_gate_npm_but_only_record_os_findings`: Browserfall
  nur mit allen Schritten, ohne Fehler und mit gegatetem npm-Audit.
- `test_tmpfs_destination_is_rejected_before_fetch`: kein Build-Ergebnis
  auf tmpfs, das einen Reboot nicht überlebt.
- `test_csv_export_correlates_with_api_click_events`: CSV-Export muss jeden
  API-Klick genau einmal mit Event-ID, Empfänger, Zeit und Typ enthalten.
- `test_all_required_runtime_cases_must_pass_without_skip`:
  fehlende/übersprungene Laufzeitprüfungen zählen nicht als Abnahme.
- `test_campaign_review_names_are_not_sent_as_create_fields`,
  `test_kernel_route_check_rejects_default_route_without_requiring_ip_tool`
  und `test_log_verification_failure_still_cleans_real_secret_directory`:
  tatsächliche Harness-Fehler reproduziert und abgesichert.

Der zusätzliche **explizite Podman-Integrationstest**
`python3 images/ruphish/pilot_cleanup_acceptance.py` simuliert eine erstellte,
aber noch nicht registrierte eigene Volume und prüft gleichzeitig, dass eine
Volume mit anderem Run-Label erhalten bleibt. Keine Container/Netze sind für
die schnellen CI-Unit-Tests erforderlich.

Native Upstream-Tests mit `ignored` sind nicht bestanden: im beobachteten Lauf
waren unter anderem die PostgreSQL-Fixtures nicht aktiv. Ihre Anzahl und
Gründe offen ausweisen; den eigenen isolierten PostgreSQL-Pilot nicht damit
ersetzen. Lokaler Dump/Restore ist wiederum kein CNPG-/Garage-Backupnachweis.

Nachbau und aktueller Abnahmestand: [Runbook](../runbooks/ruphish-pilot.md).

## Alte Runtime-Layer und neue glibc-Advisory (21.12.2026)

Der Phasenbuild bestand 407 Rust-/118 UI-Tests, scheiterte anschließend
aber an Runtime-HIGH CVE-2026-136270 in vier glibc-Paketen `2.44-r31`.
Ein gecachter Installationslayer bleibt zeitlich alt, auch wenn heute ein
neues Anwendungsbinary hineinkopiert wird. Die frische Trivy-Datenbank
blockierte den Kandidaten richtig.

Mit ausdrücklicher Freigabe ausschließlich die vier vorhandenen
glibc-Pakete auf `2.44-r34` angehoben, die ursprüngliche Paketlayer
beibehalten und das Inventory nach dem Update neu erzeugt. Tatsächlicher
Vergleich beider 43-Paket-Inventare: nur diese vier Revisionen geändert.
Keine Advisory-Ausnahme; korrigierter Runtime-Scan null Befunde.
Der Regressionstest
`test_build_passes_approved_glibc_revision_to_container_recipe` führt den
echten Bash-Runner bis zur isolierten Containergrenze aus und verhindert,
dass der freigegebene Pin nicht an die Runtime-Rezeptur weitergegeben wird.
Er gehört zu `just test`; die bestehende HIGH-/CRITICAL-Gate-Regression bleibt.

Der Runner exportiert Berichte derzeit erst nach erfolgreichem Gesamtgate.
Bei diesem Fehler wurden temporäre JSON-Berichte daher gelöscht; der
identische unveröffentlichte Kandidat wurde aus seiner Image-ID gesichert
und diagnostisch neu gescannt. Ein solcher Rescan ist kein nachträglicher
Erfolgsbeleg für den abgebrochenen Build. Laufstatus und fehlende Original-
berichte ausdrücklich dokumentieren, keine alten erfolgreichen Belege ersetzen.

## Browser-Piloten sind nicht unabhängig parallel (21.12.2026)

Zwei Aufrufe desselben Checkouts mounten dieselbe `browser_flow.mjs` mit
privatem SELinux-`:Z`. Ein paralleler Pilot scheiterte mit `EACCES`
beim Öffnen der Datei; der andere bestand. Ein neuer serieller Lauf danach
bestand ohne Sicherheitslockerung. Ein gemeinsamer Quelldateipfad ist trotz
verschiedener Runlabels also eine geteilte Hostressource.

Die beiden vollständigen Abnahmeläufe nacheinander ausführen. Für spätere
echte Parallelisierung wären getrennte laufbezogene Scriptkopien nötig,
nicht das Abschalten von SELinux. Der fehlgeschlagene Lauf bleibt sichtbar
und wird nicht gezählt; die existierenden Runlabel-/Cleanup-Regressionen
sichern weiterhin ausschließlich die jeweils eigenen Ressourcen ab.
