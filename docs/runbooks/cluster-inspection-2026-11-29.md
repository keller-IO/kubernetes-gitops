# KellerIO-Clusterinspektion vom 29.11.2026

Read-only-Momentaufnahme vom 29.11.2026, etwa 06:58–07:02 CET. Git-Sollzustand:
`origin/main` bei `9f9aa59`. Keine Secrets oder mutierenden Clusterbefehle.

## Ergebnis und Maßnahmen

Der Cluster ist betriebsbereit: 8/8 Nodes Ready, 47/47 ArgoCD-Apps Synced/Healthy,
57/57 PVCs Bound und alle zehn CNPG-Cluster mit 2/2 Instanzen gesund. Ein
**NetBox-Backup ist trotz `completed` noch nicht allein aus dem Objektspeicher
wiederherstellbar**: Das End-WAL des heutigen Standby-Backups ist nicht archiviert.
Ein verwendbares Backup vom Vortag liegt im 30-Tage-Fenster. Der GitOps-Fix setzt
`spec.target: primary` für `ScheduledBackup/netbox-pg`; nach dem nächsten Lauf
`status.endWal <= pg_stat_archiver.last_archived_wal` prüfen. CISO und Expense
verwenden diese Einstellung bereits erfolgreich.

## Soll/Ist

| Bereich | Live-Befund |
| --- | --- |
| Nodes und Workloads | 8/8 Ready; 47/47 ArgoCD-Apps Synced/Healthy; keine fehlgeschlagenen ArgoCD-Operationen oder aktuell hängenden Jobs |
| Zertifikate | 49/49 Ready; keines läuft innerhalb von sieben Tagen ab |
| Speicher | 57/57 PVC/PV Bound; 52 fehlerfreie Attachments; 6/6 Snapshots samt Contents readyToUse |
| PostgreSQL | 10/10 CNPG-Cluster 2/2 Ready; je ein aktiver physischer Slot auf der Primary, alle `reserved` und `streaming` |
| MariaDB | 5/5 CRs Ready; heutige Dumps abgeschlossen |
| Backups | 10/10 heutige CNPG-Backups `completed`; 12/12 Offsite-CronJobs zuletzt erfolgreich; NetBox-WAL-Lücke siehe oben |
| Notifications | Alertmanager: 3 E-Mail-Versuche in 48 h, 0 Integrationsfehler; tatsächliche Mailbox-Zustellung nicht geprüft |

## Alarme der letzten 48 Stunden

- Im Cluster ist nur `Watchdog` aktiv; er ist absichtlich an `null` geroutet.
  `KubeJobFailed` für `jitmgmt/bankabgleich` löste sich am 28.11. gegen 06:37 CET
  nach PR #531 und erfolgreichen neuen CronJob-Läufen auf. Der historische
  fehlgeschlagene Job vom 22.11. ist noch vorhanden, löst aber keinen Alarm mehr aus.
- Die acht externen Grafana-Regeln `kellerio-cluster-health` sind aktuell alle
  `inactive` und `health=ok`. Am 29.11. gegen 00:23 CET hatten sie kurzzeitig
  Auswertungsfehler wegen DNS-Timeout/SERVFAIL für `metrics.jit.services`; die
  Auswertung erholte sich binnen einer Minute. Die Grafana-Historien-API war nicht
  verfügbar; die Aussage über diese 48 Stunden beruht auf Journal und
  VictoriaMetrics-Serien.
- Kimai hatte 10 und NetBox-Valkey 11 fehlgeschlagene Einzelproben von je 17.280
  in 48 h, aber keine NotReady-Samples im 20-Sekunden-Raster. Beide Pods sind Ready.
  NetBox-Valkey meldet zeitweise langsame AOF-`fsync`-Operationen; Ceph-I/O
  beobachten, bevor Probe-Timeouts geändert werden.
- Außerhalb der KellerIO-Regelgruppe feuern weiterhin der Ceph-Health- und der
  Traffic-Quota-Alert. Drei `vzdump`-Stale-Alarme betreffen cloud67/VM 113 und
  u22/VM 8012 sowie 8031. Diese PBS/Proxmox-Backups gehören nicht zu den
  CNPG-/Offsite-Backups des Clusters und brauchen eigene Betriebsnacharbeit.

## PVC-Belegung und lokale PVs

52 gemountete PVCs lieferten aktuelle Kubelet-Nutzungs- und Inode-Metriken.
Höchste Belegung: VictoriaMetrics 9,42/20 GiB (48,27 %), Mastodon-PG-2
22,71/64 GiB (36,37 %), Mastodon-PG-1 22,66/64 GiB (36,29 %), Paperless-Export
1,56/5 GiB (32,20 %). Keine PVC lag in den letzten sieben Tagen über 70 %;
höchste Inode-Nutzung 4,14 %. Vier ruhende Claims und `jitmgmt-fints` hatten
zum Messzeitpunkt keine Kubelet-Serie.

**Aktuelle Verzeichnisbelegung (`du`) gegen Kubelet konnte nicht verglichen
werden:** Die dokumentierten Lesezugänge verbieten `pods/exec` und `nodes/proxy`.
Die letzten tatsächlichen `du`-Werte stammen vom 21.11.: 50/51 Claims höchstens
5 MiB Differenz, Mastodon-Valkey 178 MiB gegenüber 208 MiB Kubelet. Diese Zahlen
sind keine Messung vom 29.11. Ein künftiger Abgleich braucht einen ausdrücklich
bereitgestellten Leseweg in die Mount-Verzeichnisse.

Dedizierte Prüfung aller 57 PVs: ausschließlich dynamisches `rbd.csi.ceph.com`
mit RWO, keine `spec.local`, `hostPath`, NFS oder statischen CSI-PVs, keine doppelten
VolumeHandles/RBD-Images und keine aktive Mehrfachnutzung auf verschiedenen Nodes.
Damit existiert kein statischer lokaler PV auf einem gemeinsam genutzten
Dateisystem. Der Paperless-`consume`-Mount ist ein Inline-SMB-Volume außerhalb
des PVC/PV-Inventars und der Kubelet-PVC-Metrik.

## Replikationsslots und Backups

Auf allen zehn Primaries genau ein aktiver physischer Replikationsslot mit
`wal_status=reserved`; auf allen Standbys kein Slot. Zurückgehaltenes WAL: 0 B,
außer CrowdSec 56 B. Keine `.ready`-Dateien in den 20 geprüften `pg_wal/archive_status`-
Verzeichnissen. Alle zehn Cluster melden `ContinuousArchiving=True`; die jüngsten
Archivfehler stammen aus früheren, bereits behobenen Zeitfenstern.

NetBox: Backup `netbox-pg-20261129025500` auf Standby `-1` endete mit WAL
`000000020000000100000001`; die Primary archivierte zuletzt
`000000020000000100000000` am 28.11. 13:16:50 UTC. Der Primary-WAL-Stand lag
am Segmentanfang `1/1000000`. Das Backup vom 28.11. endet mit `...000000FF`;
dieses Segment wurde am 28.11. 13:11:49 UTC erfolgreich nach Garage hochgeladen.
Ein Restore-Test wurde nicht ausgeführt.

## Ceph und offene Betriebsaufgaben

Ceph meldet weiterhin `HEALTH_ERR` wegen `AUTH_INSECURE_SERVICE_KEY_TYPE` und
`AUTH_INSECURE_SERVICE_TICKETS`; 9/9 OSDs sind up/in, 497/497 PGs active+clean.
`osd.1` liegt bei 79,75 % knapp unter der 80-%-Nearfull-Schwelle. Slow-Op-Warnung
für OSD 0/1/8/10, DB-Stall-Warnung für OSD 0/1; `noout` ist gesetzt. Ein gemischter
Ceph-Stand 19.2.6/19.2.7 löst `DAEMON_OLD_VERSION` aus. Das sind Aufgaben der
externen Ceph-Verwaltung, keine GitOps-Manifeste; Upgrade und Auth-Härtung
separat mit dem Storage-Betrieb planen.

`Watchdog` braucht weiterhin einen externen Dead-Man-Empfänger. Die ruhenden
Claims/Snapshots bleiben eine bewusste Aufräumentscheidung. Ein aktueller
`du`-Vergleich und ein NetBox-Restore-Test stehen noch aus.

Der Proxmox-Backup-Job auf cloud67 endete am 28.11. mit nicht erreichbarem
`nasnfs`-Fleecing-Storage und am 29.11. mit `EDQUOT` beim Anlegen einer
PBS-Task-Datei unter `/var/log/proxmox-backup/tasks` (VM 2023); VM 2021 traf
zudem einen `storage-nasnfs`-Lock-Timeout. Die Jobs sind also tatsächlich
fehlgeschlagen. Die Sicherungsverzeichnisse vom 29.11. für VM 113, 8012 und
8031 enthalten kein Manifest. Jüngste nachgewiesene Manifeste: VM 113 vom 27.11.,
VM 8012 und 8031 vom 28.11. (jeweils UTC).

Nachprüfung über den Proxmox-Host u22: PBS-LXC 2000 hat eine ZFS-Rootfs-Refquota
von 10 GiB, vollständig belegt; allein die Tasklogs belegen 8,3 GiB.
Der Backup-Datastore `/backups` ist ein separates XFS-Dateisystem mit 8,0 TiB frei.
`rpool` ist online und hat 3,36 TiB frei. Nicht löschende Sofortmaßnahme für den
PBS-Betrieb: Rootfs des CT 2000 um 10 GiB erweitern, dann native
`task-log-max-days`-Retention auf 30 Tage setzen und die drei Backups nachholen.
Vor jedem Nachlauf die PBS-API-Erreichbarkeit von den Proxmox-Nodes prüfen:
cloud67 meldete zuletzt `No route to host`. `nasnfs` ist auf cloud67 inzwischen
wieder gemountet. Für Rootfs-Größe und Tasklog-Retention wurde in
`cfgmgmt01:/etc/ansible` keine bestehende deklarative Verwaltung gefunden;
die PBS-Betriebsänderung gehört daher in einen separaten Infrastrukturvorgang.
