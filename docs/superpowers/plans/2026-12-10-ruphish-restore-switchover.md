# Ruphish Restore and Switchover Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Echte Wiederherstellung und Primärwechsel mit erhaltenen synthetischen Kampagnendaten nachweisen.

**Architecture:** Physischer Restore in neuem u22-LXC neben Garage; Produktion bleibt unangetastet. Danach genau ein geplanter CNPG-Switchover mit vorher/nachher verglichenem App-/Datenzustand.

**Tech Stack:** Proxmox LXC/local-zfs, Barman, PostgreSQL 18, Podman, CNPG, Ruphish API/Chrome.

**Spec:** [Incident-Entwurf](../specs/2026-12-10-ruphish-prod-abnahme-design.md).

## Global Constraints

- Incident `ruphish-prod-abnahme`; kein Restore-Klon im Cluster.
- u22 `192.168.23.5` über Jump `192.168.23.19`, neue IDs vor Anlage prüfen.
- Nur eigener neuer LXC, höchstens 2 CPUs, begrenzte Ressourcen.
- Temporärer Restore-Key nur read auf `backup-ruphish`; keine Bestandsobjekte löschen.
- Identisches produktives App-/PG-Image, Mailer aus, Klon archiviert niemals.
- Switchover erst nach Restore-PASS und abgegrenztem Readiness-Risiko.

## Review Focus

- Historische CT-IDs/IPs dürfen keine fremden Ressourcen überschreiben.
- Ein Backup ohne archiviertes End-WAL oder ohne neueste Marker reicht nicht.
- Klon darf Produktion weder als DB noch als WAL-Archivziel benutzen.
- Schema-Validierung/Login/Klick/CSV müssen nach Restore tatsächlich funktionieren.
- App-Neustart oder fehlende Pool-Recovery bedeutet Switchover-FAIL, nicht PASS.

### Task 1: Isolierter Restore

**Files:** Create `scripts/ops/ruphish-restore-test.sh`,
`scripts/ops/test-ruphish-restore-test.sh`;
Modify `justfile` (Test-Einbindung), Cluster-Runbook und Readiness.

**Interfaces:** Consumes frisches nach Rotation erstelltes Primary-Backup,
archiviertes End-WAL, tatsächliche Image-Digests und Kampagnenbaseline;
produces einen Secret-freien Restore-Report und IDs ausschließlich eigener Ressourcen.
Skriptaufruf: `ruphish-restore-test.sh MODE MANIFEST_JSON`, ausschließlich im
eigenen Klon. Proxmox-Provisionierung/Cleanup erfolgen getrennt am u22-Host.
Manifestfelder: incident, run_id, expected_hostname, backup_id,
backup_stopped_at, rotations_completed_at, end_wal, pg_image, app_image,
backup_endpoint, backup_destination, backup_server, tls_server_name,
baseline_path, s3_env_file, app_env_file. Secret-Felder sind nur Dateipfade;
das JSON enthält keine Credential-Werte. Hostname muss zum Ownership-Record
des frisch erzeugten LXC passen. Remote-Container-Contexts werden abgelehnt.

- [ ] Skript-Gates zuerst testen: falscher Host/Incident, belegter Pfad,
  fehlende Digests, schreibfähiger Restore-Key, falsche PG-Major und
  Produktions-DB-/Archivziele müssen vor mutierenden Schritten abbrechen.
  Kontrollierte CLI-Fixtures verwenden; niemals CI an Live-Ziele anbinden.
- [ ] RED beobachten; dann enges Incident-/Ownership-geprüftes Skript mit
  Modi preflight/restore/verify/cleanup implementieren. Kein generisches
  Proxmox- oder Secret-Framework. Live-Mutationen mit begründeter Guardrail-Ausnahme.
  Run: `nix develop --command bash scripts/ops/test-ruphish-restore-test.sh`.
  Zunächst fehlende Gates als FAIL, nach Implementierung ausschließlich PASS;
  zusätzlich `bash -n scripts/ops/ruphish-restore-test.sh`.
- [ ] LXC-ID, IP und local-zfs-Kapazität aktuell prüfen, neue Auswahl mit
  Incident-Label/Ownership-Manifest speichern. Keine vorhandenen CTs verändern.
- [ ] 2 CPUs, 2 GiB RAM, Swap 0 und 20 GiB local-zfs verwenden.
  Vor Anlage mindestens 3 GiB MemAvailable und 25 GiB lokalen Platz sowie
  ruhigen PBS/Garage-Zustand verlangen. Freie ID über Proxmox-Next-ID und
  IP über DHCP ermitteln; bei fehlender Kapazität/Lease stoppen.
- [ ] Temporären RO-Key sicher provisionieren. Eigener Test-PUT muss 403
  sein; LIST/GET benötigter Backups erfolgreich. Keine Werte in Logs.
- [ ] Exaktes abgeschlossenes Backup und End-WAL auswählen; produktive
  Kampagne 1/Klickdaten/CSV normalisiert und Secret-frei als Baseline erfassen.
- [ ] Backup-Zeit zwingend gegen Abschluss aller aktiven Passwort-/API-
  Rotationen und Restart-Negativtests prüfen. Ein älteres S3-Cutover-Backup
  wird abgelehnt, auch wenn es completed ist.
- [ ] Barman-Restore mit passendem PG-18-Digest; Recovery-Parameter gegen
  aktuelle Quelle prüfen, nur Klon-Konfiguration ersetzen. `archive_mode=off`,
  isoliertes Netzwerk, Klon-eigene DB-/TLS-Daten; produktives TLS unverändert.
- [ ] WAL-Replay bis zum festgelegten Marker belegen. App mit demselben
  produktiven Digest und `--disable-mailer` starten, Schema-Check nicht umgehen.
- [ ] Nutzer-Login über lokalen Tunnel/Handoff mit geändertem Passwort;
  gleiche Kampagne/Klick-Event/CSV nachweisen. Nur gestarteter Postgres reicht nicht.
- [ ] Auch im Klon alte exponierte Passwort-/API-Zugänge negativ und neue
  positiv testen. Vor diesem Test darf der Klon nicht produktiv erreichbar
  sein; alten Backup-Zustand niemals als Authentifizierungsfreigabe behandeln.
- [ ] GREEN für Skript-Regressionssuite; `just validate`, unabhängiges Review,
  PR/CI und tatsächlicher Restore-PASS getrennt dokumentieren.
- [ ] Nur nach Ownership-Prüfung eigene Klon-Ressourcen und RO-Key entfernen.
  Vorhandene Garage-Backups und Produktion bleiben unverändert.

### Task 2: Ein kontrollierter Switchover

**Files:** Modify Cluster-Runbook und Readiness; keine vorsorglichen App-/DB-
Manifeständerungen.

**Interfaces:** Consumes Restore-PASS, Rotation-PASS und Readiness-Bewertung;
produces Vorher/Nachher-Belege eines einzigen geplanten Primärwechsels.

- [ ] Vorab beide Instanzen healthy, Standby nachweislich aufgeholt,
  Archiving/Backup grün, keine laufende App-/DB-Reconciliation prüfen.
  MCP-read-only für Inspektion; Admin nur für benannten Incident-Schreibschritt.
- [ ] App-Pod-UID, Container-ID, Restart-count und Ready-Zustand sowie
  aktuelle Primary-/Standby-Namen speichern. Kampagne/Klick/CSV erneut sichern.
- [ ] Einmalig auf den aktuell gesunden Standby promoten; Namen frisch
  ermitteln, nicht den historischen `ruphish-pg-2` blind verwenden.
  Falls Plugin fehlt, dessen dokumentierte Operator-Schnittstelle vorab
  prüfen; keine erzwungene Promotion und kein improvisierter SQL-Failover.
- [ ] Bestehende kubelet-Probes, CNPG-Status und RW-EndpointSlice beobachten;
  keinen zweiten Readiness-Poller aufsetzen.
- [ ] Nach Recovery einmal regulären App-API/UI-Zugriff und CSV prüfen.
  Primärwechsel und gleiche Marker nachweisen; App-Pod/Container/Restart-count
  müssen unverändert sein. Neue Timeline muss erfolgreich archivieren.
- [ ] Bei Misserfolg sofort FAIL dokumentieren, keine Promote-/Restart-
  Schleife. Eine Rettungsaktion getrennt mit konkretem Zustand abstimmen.
- [ ] Bei PASS die Produktionsreadiness aktualisieren, unabhängigen
  Ergebnisreview durchführen und operative Nachweise zum Doku-Host kopieren.

## Abschluss

Punkte 1–3 erst nach allen jeweiligen Positiv-/Negativtests, realem Restore,
echtem Switchover und abgeschlossenem Readiness-Gate als erledigt markieren.
Kein Rückschluss auf SMTP-/Empfänger-/öffentliche Produktionsfreigabe.
