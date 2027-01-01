# Runbooks

Operative Schritt-für-Schritt-Anleitungen (Restore, Rotationen, Incident-Response).
Pro Vorgang eine Markdown-Datei.

- [cnpg-backup-alert-mail.md](cnpg-backup-alert-mail.md) — CNPG-Backup-Warnungen je Alarmtyp buendeln und unveraenderte Probleme taeglich wiederholen.
- [cluster-inspection-2027-01-01.md](cluster-inspection-2027-01-01.md) — Clusterzustand, Backup-/PV-/WAL-Prüfung, Phonebook-TLS-Fix und Grenzen der direkten Verzeichnis-/Slotprüfung.

- [talos-autoupdate.md](talos-autoupdate.md) — Aktivierung, Drain-/Recovery-Gates und Abnahme automatischer Talos-Patches.
- [talos-live-audit-2026-10-18.md](talos-live-audit-2026-10-18.md) — verifizierte Nodes, N-1-Kapazitaet, Datenbanken, Backups und konkrete Freigabeschritte.
- [cluster-inspection-2026-10-20.md](cluster-inspection-2026-10-20.md) — Read-only-Bestandsaufnahme von Workloads, Speicher, CNPG/WAL, Alert-Historie und noch offenen Benachrichtigungs-/Bereinigungsschritten.
- [cluster-inspection-2026-10-31.md](cluster-inspection-2026-10-31.md) — Read-only-Bestandsaufnahme: ingress-nginx-OOMKills, Kapazitaet wrk3, Speicher, CNPG/Backups, stumme Alarmierung und offene Empfehlungen.
- [cluster-inspection-2026-11-03.md](cluster-inspection-2026-11-03.md) — Read-only-Bestandsaufnahme: 5 von 9 CNPG-Basisbackups in der Nacht fehlgeschlagen (Garage-Timeouts, mdcheck auf u22), Alarmierungsluecke, Speicher, Slots und offene Entscheidungen.
- [cluster-inspection-2026-11-13.md](cluster-inspection-2026-11-13.md) — Bestandsaufnahme: Slot-WAL-Obergrenze und CNPG-Alarmregeln behoben (#481), Roundcube-OOM durch Bildvorschauen, yealink-Ursache (entwertetes App-Passwort), Speicher und offene Punkte.
- [cluster-inspection-2026-11-18.md](cluster-inspection-2026-11-18.md) — Bestandsaufnahme: TTL fuer abgeschlossene Jobs in elf CronJobs (#507), DNS-/Garage-Aussetzer 17.11., vmsingle-Aussetzer, Speicher und Ceph.
- [cluster-inspection-2026-11-21.md](cluster-inspection-2026-11-21.md) — Read-only-Bestandsaufnahme ohne Reparaturbedarf: Alarme 48 h, du gegen kubelet-Metrik, Slots, statische PVs, Backups, Ceph; Traffic-Ueberschreitung prometheus.radiotux.de.
- [cluster-inspection-2026-11-29.md](cluster-inspection-2026-11-29.md) — Read-only-Bestandsaufnahme: NetBox-Backup-End-WAL nicht archiviert, Alarme, Speicher, Slots, Backups und Ceph.
- [cluster-inspection-2026-12-08.md](cluster-inspection-2026-12-08.md) — Ruphish-WAL-Fehlalarm korrigiert; Sollzustand, Slots, Backups, PVCs sowie externe Ceph-/DB-/Zustellungsprobleme geprüft.
- [cluster-inspection-2026-12-10.md](cluster-inspection-2026-12-10.md) — Read-only-Bestandsaufnahme mit Backup-, Speicher- und Alarmabnahme sowie Maßnahmen für externen Ceph- und Corosync-Betrieb.
- [cluster-inspection-2026-12-29.md](cluster-inspection-2026-12-29.md) — Clusterzustand, 48h-Alerts, Verzeichnis-/PVC-Abgleich und genehmigte Recovery von sieben blockierten CNPG-Backup-Queues mit End-WAL-Abnahme.
- [cluster-inspection-2026-12-17.md](cluster-inspection-2026-12-17.md) — Read-only-Bestandsaufnahme: vmalert-Timeouts, Ceph-Health- und Kapazitätsbefund, Speicher, CNPG-WAL/Backups und offene Verifikationen.
- [netbird-cluster-access.md](netbird-cluster-access.md) — Read-only-Clusterzugang ueber den jit-Tenant und Proxy-Policy-Diagnose.

- [inbetriebnahme.md](inbetriebnahme.md) — Go-Live-Checkliste (Blaupause → Produktion),
  über beide Repos, mit Shell-Commands und Datei-Hinweisen.
- [mailman-migration.md](mailman-migration.md) — Migration der Mailman-3-Suite von `192.168.2.15` nach Kubernetes.
- [rspamd-ollama-integration.md](rspamd-ollama-integration.md) — Deaktivierter lokaler Ollama-Rollout auf beiden externen Rspamd-Scannern mit Benchmark-, Shadow-, SMTP- und Rollback-Gates.
- [cloud-dev-proxy-cutover.md](cloud-dev-proxy-cutover.md) — `cloud-dev.savar.de` vom direkten Traefik-Backend auf nginx-inc im Cluster umstellen.
- [paperless-v3-upgrade.md](paperless-v3-upgrade.md) — Zweistufiges Upgrade von Paperless-ngx 2.20.15 auf 3.x mit Preflight und Rollback-Gates.
- [mariadb-lts-upgrade.md](mariadb-lts-upgrade.md) — Stufenweises MariaDB-Server-Upgrade 11.4 → 11.8 → 12.3 mit Pre-Upgrade-Dumps und Rollback.
- [docker15-retirement.md](docker15-retirement.md) — Direkter WAN-Cutover auf nginx-inc `.246` und kontrollierte Abschaltung von `192.168.2.15`.
- [ciso-assistant-setup.md](ciso-assistant-setup.md) — CISO Assistant (VVT/GRC) auf `grc.jit.services`: Vor-Merge-Schritte, Keycloak-Client, Zugriffstest.
- [sops-recipients.md](sops-recipients.md) — age-Empfänger für die Secrets ergänzen oder entfernen (inkl. `sops updatekeys` über beide Repos).
- [mastodon-migration.md](mastodon-migration.md) — Migration von `jit.social` (mastodon02, `192.168.2.233`) nach Kubernetes.
- [mastodon-betrieb.md](mastodon-betrieb.md) — Repliken, PDBs und Drain-Prüfung für `jit.social`; Valkey als bekannter Single Point of Failure.

Weitere noch zu erstellen — siehe TODOs in
`docs/PRODUCTION-READINESS.md` (Abschnitt 11 Backup & DR).
