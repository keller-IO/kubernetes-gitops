# Clusterinspektion 29.12.2026 — CNPG-Backupstau behoben

Bestandsaufnahme ab 20:52 UTC, Recovery-Ausführung 21:29:49–21:30:19 UTC,
SQL-/Backup-Nachkontrolle bis 21:47 UTC, abschließende Alarmprobe 21:49 UTC.
Alarmhistorie: 27.12.2026 21:00 bis
29.12.2026 21:00 UTC, Abtastung 60 Sekunden. Der Alarmverlauf ist eine
Metrik-Abtastung und kein lückenloses Alertmanager-Ereignisjournal.

## Ergebnis

Der Cluster war für Workloads bereit. Sieben CNPG-Backup-Queues waren nach
einem Garage-Verbindungsproblem vom 28.12. festgefahren. Die genehmigte, enge
Recovery wurde am 29.12. ausgeführt: nur Statusänderungen an sieben Backup-CRs.
Alle sieben automatisch neu gestarteten Backups sind `completed`; ihre
End-WAL-Segmente sind laut SQL-Nachkontrolle auf derselben Timeline archiviert.
Der Backup-Stau ist behoben. Ein Restore-Nachweis liegt nicht vor; externe
Ceph- und Monitoring-Befunde bleiben offen. Der einzige manuelle Live-Eingriff betraf
die sieben Backup-Status. Datenbanken, PVCs oder S3-Objekte wurden nicht
gelöscht; die automatischen Folgesicherungen schreiben regulär nach S3.

| Bereich | Verifizierter Stand |
| --- | --- |
| Nodes | 8/8 Ready auf Kubernetes v1.36.0, keine Disk-/Memory-/PID-/Netzwerk-Pressure-Bedingung |
| ArgoCD | 49/49 Healthy/Synced; Repo-Sollstand b2f4dac29ea0b2d3cfd480d8eeb95fec53d616a9 entspricht unabhängig abgefragtem origin/main |
| Workloads | 70 Deployments, 16 StatefulSets, 8 DaemonSets bereit; WordPress-3 Deployment absichtlich 0/0 |
| Pods | 277: 178 Running, 69 Completed, 30 historische Error-Job-Pods; kein Pending oder aktueller CrashLoop |
| CNPG | 11 Cluster, jeweils 2/2 bereit; Ready und ContinuousArchiving True. LastBackupSucceeded ist auch bei den sieben blockierten Sicherungen True und ersetzt keine Alters-/Queue-Prüfung. |
| MariaDB | 5/5 aktuelle MariaDBs Ready, mysql_up jeweils 1 |
| Jobs/CronJobs | 120 Jobs: 90 Complete, 30 Failed, keiner aktiv oder hängend in Löschung. Keine Überschreitung der 7d-TTL um mehr als eine Stunde. 31 CronJobs ohne aktive Jobs; aktuelle Erfolge außer zwei absichtlich pausierten Plänen |
| Zertifikate | 53/53 Ready; frühestes Ende 31.01.2027 08:38 UTC, Netbox |
| PV/PVC | 60/60 Bound, 60 eindeutige CSI-Handles; alle RBD, RWO, ceph-rbd. Kein Resize/Terminating-Zustand |
| Datei-Backups | Alle 13 jüngsten Familien vom 29.12. erfolgreich; alle 13 vom 28.12. fehlgeschlagen |
| MariaDB-Backups | 5/5 tägliche Sicherungen vom 29.12. abgeschlossen, 30d Retention |

Nur cp3 trägt das Freigabelabel `keller.io/talos-upgrade=enabled` und läuft
auf Talos v1.14.8; die übrigen sieben Nodes bleiben auf v1.14.4. Das entspricht
der aktivierten Canary-Auswahl und dem v1.14.8-Plan im geprüften `main`.

## P1: CNPG-Backup-Queue-Deadlock und Recovery

| Namespace | Blockierendes Backup | Letzter Erfolg vor Recovery (UTC) |
| --- | --- | --- |
| crowdsec | crowdsec-pg-20261228021000 | 27.12. 02:10:11 |
| goloom | goloom-pg-20261228025000 | 27.12. 02:50:11 |
| mailman | mailman-pg-20261228020000 | 27.12. 02:17:42 |
| monitoring-db | monitoring-pg-20261228023000 | 27.12. 02:30:16 |
| netbox | netbox-pg-20261228025500 | 27.12. 02:55:15 |
| paperless-ngx | paperless-pg-20261228020000 | 27.12. 02:00:23 |
| roundcube | roundcube-pg-20261228020000 | 27.12. 02:00:22 |

Alle sieben standen seit dem 28.12. in `walArchivingFailing`, ohne backupId und
ohne abgeschlossene Reconciliation. Ihre ScheduledBackups hatten den 29.12.
als nächsten Termin, aber keinen neuen Lauf angelegt. Metriken bestätigten
66–67 Stunden alte Sicherungen und sieben aktive CNPGBackupTooOld-Warnungen.
Ciso Assistant, Expense und Ruphish haben dagegen aktuelle Backups vom 29.12.;
Mastodons Wochenbackup vom 27.12. ist zeitlich korrekt.

Logs belegen Garage-Verbindungstimeouts am 28.12. zu 192.168.23.21:3900.
Betroffen waren WAL-Uploads, WAL-Restore-Zugriffe und weitere Backup-Pfade.
Die Ursache des damaligen Garage-/Netzwerkproblems ist nicht bestimmt.
Aktuell zeigen alle elf Primaries erfolgreiche WAL-Archivierung und keine
wartenden `.ready`-Dateien. Die alte Backup-Phase erholt sich trotzdem nicht.

Das Verhalten passt zu CNPG issue 10385: https://github.com/cloudnative-pg/cloudnative-pg/issues/10385. Der installierte Operator ist 1.30.2; der zugehörige Upstream-PR 12141 ist offen: https://github.com/cloudnative-pg/cloudnative-pg/pull/12141. Status-Recovery löst nur den blockierten Lauf, sie behebt den Operatorfehler nicht.

### Durchgeführte Recovery und Abnahme

Incident: `CNPG-Backupstau-2026-12-28`.

Vor der Ausführung bestätigten frische Metriken auf allen 22 Instanzen leere
WAL-Archivwarteschlangen. Unmittelbar vor jeder Statusänderung wurden
Clusterbereitschaft, `ContinuousArchiving` und das jeweilige Backup neu gelesen. Es wurden genau
die sieben oben genannten Backup-CRs am `status`-Subresource geändert.
Atomare JSON-Patches testeten UID, resourceVersion und Phase
`walArchivingFailing`; danach setzten sie `phase: failed`, protokollierten
den Grund und `reconciliationTerminatedAt`. Alle sieben Patchaufrufe endeten
mit Exit 0. Die Ausführungsbelege liegen in
`/tmp/keller-inspection-20261229/recovery-execution.json` (nicht im Repo).

Die bestehenden ScheduledBackups erzeugten automatisch alle sieben Folgeläufe
mit dem bislang verpassten Termin vom 29.12. Die abschließende Objektabfrage
um 21:47 UTC bestätigte alle sieben als `completed`:

| Namespace | Neues Backup | `status.stoppedAt` (UTC, 29.12.) | `endWal` |
| --- | --- | --- | --- |
| crowdsec | crowdsec-pg-20261229021000 | 21:30:12 | 00000006000000A90000003C |
| goloom | goloom-pg-20261229025000 | 21:30:11 | 000000030000005100000038 |
| mailman | mailman-pg-20261229020000 | 21:44:26 | 000000060000001500000093 |
| monitoring-db | monitoring-pg-20261229023000 | 21:32:45 | 000000040000004F000000B6 |
| netbox | netbox-pg-20261229025500 | 21:31:13 | 000000020000000100000079 |
| paperless-ngx | paperless-pg-20261229020000 | 21:31:17 | 000000040000007C0000001F |
| roundcube | roundcube-pg-20261229020000 | 21:31:10 | 00000004000000BB00000041 |

`stoppedAt` ist der im Backup-Katalog erfasste Endzeitpunkt; das spätere
Log-/Controller-Completion-Ereignis ist davon zu unterscheiden. Frische
SELECT-Abfragen auf allen elf Primaries bestätigten für das jeweils jüngste
abgeschlossene Backup dieselbe Timeline von `endWal`, `last_archived_wal`
und Primary-Checkpoint. Das normalisierte 24-Hex-Zeichen-Archivsegment lag
jeweils mindestens beim End-WAL; keine `.ready`-Dateien warteten. Die
Mailman-Nachkontrolle um 21:46:51 UTC erfasste bereits den neuen Folgelauf.

`LastBackupSucceeded=True` war während des Staus irreführend, weil es den
älteren Erfolg abbildete. Alter, konkrete Backup-Phase und End-WAL müssen
zusammen geprüft werden. Der Queue-Stau ist behoben; ein separater Restore
aus Garage bleibt als Wiederherstellbarkeitsnachweis offen. Die dauerhafte
Behebung hängt am Upstream-Fix; kein Operator-Bump ohne Release und Renderprüfung.

## Alerts und Notifications

In der Alert-Momentaufnahme um 21:00 UTC firing: Watchdog und die sieben
genannten CNPGBackupTooOld-Warnungen; keine pending Alerts. Die erneute
Abfrage um 21:48:59 UTC nach der Recovery lieferte ausschließlich Watchdog:
alle sieben Altersalarme waren aufgelöst, keine pending Alerts. Die Backup-Alarme begannen im
60-Sekunden-Verlauf am 28.12. etwa 14:31–15:26 UTC.

Im 48-Stunden-Fenster sind außerdem inzwischen beendete WAL-Archivierungs-,
Replikations-, PVC-Füllstands-, Pod-Crashloop-/NotReady-, TargetDown- und
JobFailed-Alarmintervalle sichtbar. Die WAL-/PVC-/Pod-Signale enden überwiegend
am 28.12. gegen 07:40–08:07 UTC. Backup-Alarme für Ciso, Expense und Ruphish
endeten mit den erfolgreichen Sicherungen am 29.12. gegen 02:21–02:42 UTC.
Der gespeicherte 60-Sekunden-Verlauf ist eine abgetastete Metrik, kein
lückenloses Alertmanager-Ereignisjournal.

vmalert hatte 18 Alerting- und 19 Recording-Auswertungsfehler in 48 Stunden;
in den letzten sechs Stunden jeweils 12. Logs und Slow-Query-Meldungen
bestätigen Timeout-Bursts am 27.12. um 23:34 sowie am 29.12. um 18:16–18:17.
VMSingle-Slow-Queries erreichten 26,376 Sekunden. Die Momentaufnahme zeigt
83/83 Scrape-Targets up; vmagent-Drop-Zähler stiegen nicht. Ressourcenwerte
zum Prüfzeitpunkt erklären die historischen Bursts nicht sicher.
Keine pauschale Timeout-/Concurrency-Erhöhung ohne Ursachenmessung.

Alertmanager-Zähler: 253 Benachrichtigungsversuche und 0 endgültige Fehler
in 48 Stunden. Der Logauszug enthält 42 SMTP-451-Retries, jeweils gefolgt von
Notify success. Das belegt die Annahme durch den Versandweg, keine unabhängige
Zustellung an einzelne Empfänger; es wurde keine Testnachricht versendet.

Externes Grafana um 21:00 UTC: Ceph-Health und ein im Corosync fehlender Proxmox-Node
alarmieren; vier Redis-Session-Instanzen auf nc04 melden Alerting(NoData).
NoData ist kein bewiesener Redis-Ausfall. Live auf cloud65 bestätigt:
Corosync erwartet elf Stimmen, hat zehn und bleibt bei Quorum sechs quorate.
Node-ID 9 gehört laut bestehender Konfiguration zu `pve2`; dessen geplante
Stilllegung ist seit Dezember dokumentiert. Der Alarm zeigt somit einen
realen, bekannten Soll-/Ist-Unterschied im noch nicht abgeschlossenen
Mitgliedschaftsrückbau. Konfiguration und erwartete Stimmen erst nach
abgestimmtem Rückbauplan ändern, nicht den Alarm durch blindes Entfernen von
Stimmen beseitigen. Die Redis-Messkette benötigt einen gesonderten Abgleich.

## Speicher, Verzeichnisse und Replikationsslots

Alle 55 aktuell gemounteten PVCs wurden mit `du -skx` und `df -Pk` direkt
gegen zeitnah davor/danach abgefragte Kubelet-Metriken geprüft. Zwei reine
`subPath`-Mounts (`crowdsec-db-pvc`, `kimai-data`) und Golooms werkzeugarmes
Image ließen sich zunächst nicht an der vollständigen Volume-Wurzel messen.
Diese drei Lücken wurden über bereits vorhandene Mounts der RBD-CSI-
Nodeplugin-Pods geschlossen: konsumierende Pod-UID, PV-Name, Node und exakte
`df`-Mountzeile bestätigten jeweils die Zuordnung zur PVC-Wurzel. Es wurden
keine Pods, Werkzeuge oder Mounts angelegt. Für die vier ungemounteten
Altbestände und den abgeschlossenen Jitmgmt-Job gab es keine direkte Messung.

Die Dateisystemkapazität aus `df` entsprach auf allen 55 Volumes exakt der
Kubelet-Metrik. Die belegten Bytes aus `df` lagen bei 54/55 innerhalb von
5 MiB; die größte Abweichung betrug bei VMSingle 6,207 MiB. `du` lag bei
52/55 innerhalb von 5 MiB. Auf Mailman-PG-2 und Paperless-PG-2 zeigte `du`
jeweils 32,004 MiB weniger als `df` und Kubelet, während diese beiden
Dateisystemmessungen übereinstimmten. Die Ursache dieser Differenz wurde
nicht bestimmt; sie ist kein Beleg für falsche Kubelet-Werte oder einen
aktuellen Füllstandsengpass. Gezielt wiederholte Messungen um 21:37–21:39 UTC
bestätigten die beiden 32-MiB-Differenzen bei unveränderten Kubelet-Werten;
auch eine `du`-Messung auf PGDATA statt der PVC-Wurzel erklärt sie nicht.
Auf dem aktiven VMSingle änderten sich die
Metriken im 79-Sekunden-Messfenster um 1,973 MiB.

Höchste Belegung: VMSingle etwa 51,37 %,
Mastodon-DB ca. 36,9 %, Paperless-Export 36,9 %. Höchste Inode-Belegung:
Matomo 4,15 %.

Die direkten SQL-Abfragen erfassten elf aktive physische HA-Replikationsslots. Zehn hielten
0 B WAL zurück, Ruphish in dieser Messung 416 B. Jede Primary hat
ein streamendes Replica; der größte nicht-NULL-Replay-Lag der SQL-Abfrage
betrug 0,01066 Sekunden.
Alle 22 Instanzen liefern den erwarteten Primary-/Standby-Modus. Read-only
SQL (`default_transaction_read_only=on`, SELECT-only) wurde auf allen 22
Instanzen ausgeführt; jede Primary hatte einen physischen HA-Slot, Replicas
hatten keine Slots. Alle elf Standbys streamten asynchron; es gab keine
logischen, temporären oder Standby-Slots. Jede Primary hatte genau einen
aktiven physischen CNPG-Slot mit `wal_status=reserved` und positiver
`safe_wal_size`. NetBox meldete kurzzeitig zwei `.ready`-Dateien, die in
der SELECT-Nachkontrolle um 21:32:40Z nicht mehr vorhanden waren. Fehlende
oder NULL-Lagwerte werden nicht als Null-Lag interpretiert.

Fünf Instanzen (CrowdSec, Goloom, Monitoring, Roundcube, Ruphish) hatten
39–46 kumulative Neustarts. Ihre vorherigen Container beendeten sich am
28.12. 07:33–07:38 UTC mit CNPGs WAL-Speicher-Schutzfehler
`no free disk space for WALs`; die laufenden Container starteten um
07:38–07:43 UTC. PR #607 hatte am selben Tag bereits sechs CNPG-PVCs auf
20 GiB erweitert. Dieser historische Vorfall ist kein Beleg für einen
weiteren PVC-Engpass; es wurde keine weitere Vergrößerung empfohlen. Eine
Zuordnung zu einem bestimmten Slot oder externen Ceph ist nicht nachgewiesen.

Dedizierte Live-PV-Prüfung: alle 60 Objekte verwenden rbd.csi.ceph.com mit
60 verschiedenen volumeHandles; keine spec.local-, hostPath-, NFS- oder
anderen statischen/shared-filesystem-PVs. Damit besteht aktuell kein belegter
Fall einer lokalen PV-Verzeichnisbelegung auf einem gemeinsamen Dateisystem.

Vier ungemountete Altbestände bleiben erhalten: Authentik-Valkey 1Gi, Kite
1Gi, WordPress-3 alte MariaDB 8Gi und alter WordPress-Claim 5Gi. Für sie ist
eine Aufbewahrungsentscheidung erforderlich; nichts wurde gelöscht.
Jitmgmt-fints 1Gi ist nur von behaltenen abgeschlossenen Bankabgleich-Pods
referenziert, was zum Job-Betrieb passt.

## Externes Ceph

9/9 OSDs up/in, 497/497 PGs active+clean, aktueller Commit-/Apply-Latenzbereich
1–6 ms. Kein noout mehr gesetzt. Rohbelegung 75,61 %, OSD 1 bei 83,06 %
mit ca. 162 GiB frei, nur 1,94 Prozentpunkte unter der 85-%-Nearfull-Schwelle.
HEALTH_ERR bleibt: unsichere Auth-Schlüssel/Tickets, historische Slow-Ops,
DB-Stalled-Read-Warnung für OSD 0, Versionsmix 19.2.6/19.2.7 und zu großer
MDS-Cache (4 GiB bei 2 GiB Ziel) mit 2.092 Strays. Kapazität und OSD-0-Gerät
benötigen priorisierte Betriebsprüfung. Keine blinde Flag-/Key-/Daemonänderung;
eine Kausalverbindung zum Backup-Vorfall ist nicht nachgewiesen.

## Zugang, Freigaben und Grenzen

Die Inspektion nutzte den Read-only-Kubernetes-MCP und anschließend die
verifizierte Identität system:serviceaccount:hermes-readonly:hermes auf Hermes
sowie den Grafana-Viewer-Datenquellenproxy über den dokumentierten Jump-Host
192.168.2.23. Es wurden keine Kubernetes-Secrets ausgelesen. Die lokale
Admin-Kubeconfig wurde nur für die ausdrücklich freigegebenen Exec-
Lesediagnosen und die sieben Statuskorrekturen verwendet.

Für diese Inspektion wurde eine eng begrenzte read-only `exec`-Ausnahme für
`du`/`df` und `SELECT` genutzt. Die sieben Statusänderungen erfolgten unter
der benannten Incident-Freigabe `CNPG-Backupstau-2026-12-28`; diese Ausnahme
begründet keine weiteren Live-Schreibzugriffe.

Kein Restore, unabhängiger vollständiger S3-Inhaltsabgleich oder End-to-End-
Zustellungstest ist nachgewiesen. Die Datei-/Offsite-Backups sind getrennt von
CNPG-Datenbankbackups zu bewerten: alle 13 Dateifamilien waren am 29.12.
erfolgreich und am 28.12. fehlgeschlagen; MariaDB war 5/5 am 29.12.
abgeschlossen. Der Bericht belegt die Wiederaufnahme der Backup-Queues und
die archivierten End-WAL-Segmente, keine vollständige Wiederherstellbarkeit.
