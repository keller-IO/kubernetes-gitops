# KellerIO-Clusterinspektion vom 17.12.2026

Lesende Momentaufnahme am 17.12.2026 (Kubernetes-/Metrics-/Ceph-Snapshots etwa
05:25–05:40 UTC), Sollstand `main` bei `3113fac`. Alle Zeiten sind UTC. Die
Admin-Kubeconfig war nur für Lesezugriffe autorisiert; PostgreSQL-Abfragen
nutzten `default_transaction_read_only=on` und nur `SELECT`. Es wurden keine
Ressourcen, Backup-Läufe oder Benachrichtigungen ausgelöst.

## Soll/Ist

| Bereich | Befund |
| --- | --- |
| Nodes | 8/8 Ready, keine Memory-, Disk- oder PID-Pressure. |
| Argo CD | 49/49 Applications Healthy und Synced. |
| Workloads | 261 Pods, darunter 178 laufend; 70 Deployments, 16 StatefulSets und 8 DaemonSets vollständig bereit. |
| Speicher | 60/60 PVCs und PVs Bound; alle Ceph-RBD mit eindeutigen Volume-Handles. Für 54 Claims stimmten `du` und Kubelet-Nutzung innerhalb 5 MiB überein. Kein gemessener Claim war nahe an der Erschöpfung. Sechs Claims hatten keinen direkten `du`/`df`-Vergleich; siehe unten. |
| Node-Dateisystem | Höchste `/var`-Belegung: 76,93 % auf wrk4; übrige Nodes höchstens 68,87 %. |
| Zertifikate | 52/52 Ready, keines läuft innerhalb von 14 Tagen ab. |
| PostgreSQL | 11/11 CNPG-Cluster gesund, je zwei Instanzen bereit. |
| MariaDB | 5/5 MariaDB-CRs Ready und Running. |
| vmalert-Regeln | 37/37 Gruppen und 253/253 Regeln mit Health OK. |

## Monitoring und Alarmierung

Zum Prüfzeitpunkt war `Watchdog` der einzige aktive Alarm; keine Alarme waren
Pending. Die 48-Stunden-Historie basiert auf Abtastungen der `ALERTS`-Metrik im
60-Sekunden-Abstand und ist deshalb keine lückenlose Ereignishistorie:

- `InfoInhibitor` war am 15.12. etwa 05:36–12:01 aktiv.
- `TooManyLogs` trat etwa 09:15–10:28 und `TooManyErrorLogs` etwa 09:46–09:47
  am 15.12. auf.
- `AlertingRulesError` zeigte 44 Serien zwischen 09:12 und 09:51,
  `RecordingRulesError` 26 Serien zwischen 05:41 und 09:51. Die Zeiträume
  enthalten unterbrochene Episoden.
- vmalert zählte 638 Auswertungsfehler in 48 Stunden, aber keine in den letzten
  24 Stunden. Remote Write meldete 13 Fehler und 217 verworfene Samples;
  vmagent meldete 0 verworfene Pakete und aktuell eine leere Queue.
- Alertmanager zählte 23 E-Mail-Anfragen und 0 Fehler; vmalert meldete keine
  Fehler beim Versenden von Alarmen. Das belegt keine Zustellung an einzelne
  Empfänger.
- Die vmalert-Logstichprobe enthielt 651 Fehlerzeilen. Dieser Wert ist wegen
  unterschiedlicher Signale und Erfassungswege nicht direkt mit dem
  Metrikzähler 638 vergleichbar.

Die wiederkehrenden Query-Timeouts sind ein Anlass für gezielte Beobachtung,
aber die Momentaufnahme begründet keine Konfigurationsänderung. Die bestehende
30-s-Queue-Einstellung bleibt unverändert. Bei einer Wiederholung sollten
vmalert-Logs über das vollständige Ereignisfenster, langsame Queries und
Regelauswertungszeiten gemeinsam mit Ressourcen- und Storage-Latenzen erfasst
werden. Eine Ursache für die Fehler am 15.12. ist nicht nachgewiesen.

Der metrics-server hatte aktuell 0 Neustarts und Ready-Zustand. Seit 18.11.
wurden 66 Readiness-Events beobachtet; das jüngste war am 17.12. um 05:10.
Für die letzten 48 Stunden wurde keine Metrik mit Unready-Zustand gefunden.
Das wiederkehrende Eventmuster bleibt beobachtenswert, belegt aktuell aber
keinen Ausfall.

## Datenbanken, WAL und Backups

Alle 11 CNPG-Cluster waren gesund. Jede Primary hatte genau einen aktiven
physischen Slot (`wal_status=reserved`); alle Standbys hatten keine Slots.
Logische und temporäre Slots gab es nicht. Der WAL-Abstand lag bei 0–96 B
(96 B bei Ruphish); alle anderen Replikate waren positionsgleich. Auf allen
Primaries lagen 0 `.ready`-Dateien im `pg_wal/archive_status`.

Die zehn täglich geplanten CNPG-Backups waren am 17.12. abgeschlossen;
ihre geplanten Startzeiten lagen zwischen 02:00 und 02:55. Mastodons
Wochenbackup war zuletzt am 13.12. um 02:41 abgeschlossen. Bei allen elf
jüngsten Backups lagen `endWal`, `last_archived_wal` und die aktuelle Primary
auf derselben Timeline; `endWal` lag jeweils auf oder vor dem archivierten
Segment. Der letzte Archivierungserfolg war am 17.12. Historische
Backup-Fehler vom 03.11. blieben sichtbar; nachfolgende Backups waren erfolgreich.
`last_failed_*`-Werte vom 14.12. sind älter als erfolgreiche Archive vom 17.12.

Auf dem Ruphish-Standby protokollierte `barman-cloud-wal-restore` wiederholt
fehlende angeforderte WAL-Segmente im Archiv, zuletzt am 17.12. um 04:25.
Gegenprüfung: Cluster gesund, Primary streamte zum Standby, WAL-Positionen
stimmten überein und der gemessene Lag lag bei rund 10 ms. Aktuell gab es
keinen Hinweis auf Replay-Lag; die Archiv-Lücken bleiben nachzuverfolgen.

Alle fünf MariaDB-Cluster waren Ready. Die täglichen MariaDB-Dump-Jobs und die
konfigurierten Offsite-/Datei-Backup-Jobs waren am 17.12. erfolgreich; kein
Backup-Job war aktiv oder fehlgeschlagen. Die jeweils letzten Offsite-Jobs
endeten zwischen 02:15 und 05:10. Auch die pausierten CronJobs sind erwartbar:
Renovate und der Staging-Rechnungslauf waren suspendiert, der wöchentliche
Mastodon-Orphan-Job lief zuletzt am Sonntag, 13.12.

Erfolgreiche Jobs beweisen weder die Vollständigkeit des Objektspeichers noch
die Wiederherstellbarkeit. Es wurden kein Bucket-Inhalt unabhängig abgeglichen
und kein Restore durchgeführt.

## Speicher

Alle 60 PVs waren Ceph-RBD-Volumes mit eindeutigen Handles und RBD-Provisioner-
Annotation. Goloom verwendet einen wiedergebundenen Retain-PV. Statische lokale,
hostPath- oder NFS-PVs gab es nicht; damit auch keine lokalen PV-Verzeichnisse
auf gemeinsam genutzten Dateisystemen. 54 Claims konnten direkt mit `du` und Kubelet
verglichen werden. Die höchste Belegung war VictoriaMetrics mit rund 9,18 GiB
von 19,52 GiB. Mastodon PostgreSQL belegte rund 22,9 GiB von 62,44 GiB.

Kein direkter Dateisystemvergleich war möglich für
`authentik/data-authentik-valkey-0`, `jitmgmt/jitmgmt-fints`,
`kite/kite-storage`, `wordpress-3/data-wordpress-mariadb-0` und
`wordpress-3/wordpress`, weil kein laufender Mount beziehungsweise keine
Kubelet-Statistik verfügbar war. `goloom/goloom-data` hatte Kubelet-Statistik
(1,3 MiB von 4,84 GiB), aber das Container-Image enthält kein `du` oder `df`.
Ein fehlender Messwert belegt nicht, dass ein Claim ungenutzt ist.

Die Quellenprüfung erklärt `kite/kite-storage` als erhaltenen SQLite-Rollback-
Claim; Kite läuft auf PostgreSQL. `wordpress-3/wordpress` wird bei bewusst
auf null skaliertem Deployment mit Prune-/Delete-Schutz erhalten. Dagegen hat
`authentik/data-authentik-valkey-0` keine aktive Anwendung mehr, und
`wordpress-3/data-wordpress-mariadb-0` wird nicht von der aktuellen MariaDB
verwendet (diese nutzt `storage-wordpress-mariadb-0`). Diese zwei Altbestände
brauchen eine Aufbewahrungsentscheidung nach Prüfung von Daten und Sicherung.
Es wurde kein Volume gelöscht.

## Externer Ceph-Betrieb

Die lesende Abfrage über `cfgmgmt01` zum Proxmox-Host `pve` lief in einen
SSH-Timeout. Der alternative read-only Zugriff via ProxyJump über
`192.168.23.19` nach cloud65 bestätigte `HEALTH_ERR` wegen alter
CephX-Schlüssel-/Ticket-Warnungen. OSD 0, 1, 6, 8 und 10 meldeten
BlueStore-Slow-Ops. OSD 0/1/5/8/9/10 und `mds.cloud67` liefen mit 19.2.6,
die übrigen Daemons mit 19.2.7. Der MDS-Cache lag bei 4 GiB gegenüber 2 GiB
Zielgröße; es gab 152 Client-Inodes und 2.035 Strays. `noout` war gesetzt.

Alle 9 OSDs waren up/in und alle 497 PGs `active+clean`. Die Rohbelegung lag
bei 74,52 % (3,5 TiB verfügbar); der Kubernetes-Pool belegte 135 GiB bei
624 GiB `MAX AVAIL`. OSD 1 war zu 81,71 % belegt mit 174 GiB frei, nahe der
85-%-Nearfull-Schwelle; die übrigen OSDs lagen bei 69,78–77,59 %. Die aktuelle
Latenz war niedrig (OSD 1: 2 ms, höchster Wert: 5 ms).

Das bestätigt den aktuellen Ceph-Gesundheitsbefund, aber keinen kausalen
Zusammenhang mit den vmalert-Timeouts vom 15.12. Die aktuelle Niedriglatenz ist
eine Momentaufnahme und schließt frühere I/O-Stalls nicht aus. Der externe
Ceph-Betrieb sollte zuerst Zweck und Wartungsverantwortung von `noout` klären;
dann historische OSD-/BlueFS-Logs, Gerätegesundheit und Client-I/O vom 15.12.
korrelieren und Backfill-/Recovery-Headroom von OSD 1 prüfen. CephX-Migration
mit Kompatibilitätsprüfung und Rückfallplan sowie ein einheitlicher Patchplan
für die Daemons sind vorzubereiten. MDS-Cache und Strays sind vor einer
Cache-Änderung zu untersuchen. Abnahme: CephX-Warnungen beseitigt, PGs
`active+clean`, stabile I/O und ausreichende Kapazitätsreserve; danach 24 h
ohne neue vmalert-Auswertungsfehler oder Sample-Verluste. Keine Live-Änderung
ist durch diese GitOps-Inspektion autorisiert; es wurde nichts verändert.

## Wiederholung und Grenzen

```sh
kubectl --kubeconfig=/home/ingo/ansible/infrastructure/tofu/talos-cluster/envs/kellerIO/kubeconfig get --raw '/api/v1/namespaces/monitoring/services/http:vmsingle-vm-k8s-stack-victoria-metrics-k8s-stack:8428/proxy/api/v1/query?query=up'
kubectl --kubeconfig=/home/ingo/ansible/infrastructure/tofu/talos-cluster/envs/kellerIO/kubeconfig exec -n expense-tracker expense-pg-2 -c postgres -- env PGOPTIONS='-c default_transaction_read_only=on' psql -U postgres -d postgres -X -c 'SELECT slot_name, slot_type, active, wal_status FROM pg_replication_slots'
ssh -J root@192.168.23.19 root@cloud65 'ceph -s; ceph health detail; ceph osd df; ceph osd perf'
```

Die Prüfung ist eine lesende Momentaufnahme. Backup-Erfolg und WAL-Archivierung
wurden über Kubernetes-Status, PostgreSQL-Status und lokale Archive-Statusdateien
geprüft, nicht über einen Restore oder einen vollständigen S3-Objektabgleich.
Der Ceph-Befund stammt vom über `cfgmgmt01` erreichbaren cloud65; `pve` war
über denselben Zwischenhost nicht erreichbar. Kein kausaler Nachweis für
die vmalert-Ausfälle oder eine daraus folgende Konfigurationsänderung liegt
vor. Die aktuelle Auswertungsgesundheit des externen Grafana wurde nicht
verifiziert; seine SQLite-Instanzdaten waren veraltet.
