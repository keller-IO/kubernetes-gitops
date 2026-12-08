# KellerIO-Clusterinspektion vom 08.12.2026

Lesende Momentaufnahme ab 05:53 CET, ursprünglicher Git-Soll `25fafc2`.
Autorisierter Verzeichnisabgleich 06:27–06:33 CET; nachfolgende GitOps-Abnahme
bei `5d1ebed` ([PR #564](https://github.com/keller-IO/kubernetes-gitops/pull/564)).
Die Alarmhistorie umfasst 06.12. 04:54 bis 08.12. 04:54 UTC.
Keine manuellen Clusteränderungen, Backup-Auslösungen oder Testnachrichten.

## Ergebnis und GitOps-Korrektur

Der Cluster erfüllt seinen deklarierten Workload-Sollzustand. Ein verifizierter
Fehlalarm wird korrigiert: `CNPGWalArchivingStuck` akzeptierte den CNPG-Sentinel
`seconds_since_last_failure=-1` als frischen Fehler. Ruphish hatte tatsächlich
null Archivierungsfehler und archivierte erfolgreich etwa alle fünf Minuten.
Die Regel verlangt zusätzlich einen Fehlerzeitabstand `>= 0`; bestehende
Schwellen und die Wartezeit von 30 Minuten bleiben erhalten.

Der externe Ceph-Cluster braucht weiterhin Betriebsnacharbeit. **db12 ist
wegen voller Platte und ausgeschöpfter Verbindungen als Replica ausgefallen.**
Außerdem wurde eine fehlgeschlagene Signal-Zustellung verifiziert;
siehe Maßnahmen und Grenzen unten. Diese externen Probleme sind durch den
WAL-Alarm-Fix nicht behoben.

## Soll/Ist

| Bereich | Befund |
| --- | --- |
| Nodes | 8/8 Ready, keine Memory-/Disk-/PID-Pressure; höchste RAM-Nutzung wrk3 ca. 80 % |
| Workloads | 70 Deployments, 16 StatefulSets und 8 DaemonSets mit Soll-Replikas; 178 laufende Pods Ready, 82 abgeschlossene und 2 historische Failed-Pods |
| ArgoCD | 49/49 Healthy/Synced; bekannte ExcludedResourceWarning für bewusst ausgeschlossene EndpointSlices und eine Lease |
| Jobs | 89/91 abgeschlossen, keine aktiven oder hängenden Jobs; zwei alte Import-Fehlläufe vom 03.12., beide mit erfolgreichen Nachfolgern am 08.12. |
| Zertifikate | 51/51 Ready; keines läuft innerhalb von 14 Tagen ab |
| Netzwerk | Beide LoadBalancer-Services haben ihre Soll-IP; keine beeinträchtigten PDBs |
| Speicher | 60/60 PVCs und PVs Bound, 55/55 Attachments fehlerfrei; 6/6 Snapshots und Contents readyToUse |
| PostgreSQL | 11/11 CNPG-Cluster mit 2/2 Instanzen Ready und ContinuousArchiving=True |
| MariaDB | 5/5 CRs Ready; bewusst Einzelinstanzen ohne konfigurierte Replikation |

`wordpress-3` ist in Git bewusst auf null App-Replikas gesetzt, um Daten zu
erhalten. Sein leerer Service-Endpunkt ist daher Sollzustand. Zwei CronJobs
(`renovate` und Staging-Rechnungslauf) sind bewusst suspendiert. Eine einzelne
Liveness-Timeout-Warnung des CloudNS-Webhooks um 05:17 CET führte zu keinem
Neustart; der Pod ist Ready. Ruphish hatte beim Start am 07.12. vier Neustarts
mit Datenbank-Initialisierungsfehlern, läuft seit 16:22 CET jedoch bereit.

## Aktive und aufgelöste Alarme in 48 Stunden

Zeitangaben dieser Tabelle sind UTC. Zustandsintervalle sind aus `ALERTS` im
20-Sekunden-Raster abgeleitet, kein vollständiges Alarmereignisprotokoll.

| Alarm | Zeitraum | Bewertung |
| --- | --- | --- |
| CNPGWalArchivingStuck, Ruphish | 07.12. 15:52:20 bis Inspektion | Verifizierter Sentinel-Fehlalarm; GitOps-Fix oben |
| CNPGBackupTooOld, Ruphish | 07.12. 15:52:20 bis 08.12. 02:40:20 | Mit erstem planmäßigem Basebackup aufgelöst |
| TooManyLogs, VictoriaMetrics | 06.12. 11:31 bis 11:41:20 | Aufgelöst |
| Watchdog | Durchgehend | Erwarteter Heartbeat, weiterhin an null geroutet |

83/83 aktive Scrape-Targets waren erreichbar. In 48 Stunden gab es drei
fehlgeschlagene 20-Sekunden-Samples bei VMSingle und je eines bei Goloom-PG
und Monitoring-PG. vmalert hatte 15 Auswertungsfehler in 48 Stunden, keine in
den letzten sechs Stunden und keine Alert-Sendefehler. Die acht externen
Grafana-Regeln der Gruppe `kellerio-cluster-health` sind inaktiv und gesund.
Eine vollständige externe Grafana-Zustandshistorie war wegen API-Timeout
nicht verfügbar; aktuelle Zustände und Zustellungsjournale wurden geprüft.

## Notifications

Alertmanager verzeichnet sechs E-Mail-Benachrichtigungen in 48 Stunden und
keine Integrationsfehler. mx02 bestätigt passend sechs Annahmen und
LMTP-Übergaben an `jit-list@jitmail.de` mit `250 Ok`. Die Zustellung an einzelne
Listenmitglieder wurde nicht geprüft. ArgoCD-Notifications sind in Git
absichtlich deaktiviert; kein verwaister Controller vorhanden.

Die externe Grafana-Signal-Kette hatte am 06.12. um 05:46 UTC einen
verifizierten Zustellungsfehler: Grafana wartete 30 Sekunden auf den Webhook,
die Bridge anschließend erfolglos 45 Sekunden auf `signal-api`. `signal-api`
ist jetzt Docker-healthy und die Bridge läuft; ein späterer erfolgreicher
Versand wurde nicht nachgewiesen. Es wurde keine Testnachricht versendet.

## Replikationsslots und WAL

Alle elf Primaries und elf Standbys wurden lesend geprüft. Auf jeder Primary
existiert genau ein aktiver physischer Slot mit `wal_status=reserved`, auf
den Standbys keiner. Keine logischen, inaktiven oder invalidierten Slots.
Slot-WAL-Abstand und Replay-/Apply-Abstand sind in der Stichprobe überall
0 B; dies ist keine Zusicherung über den gesamten Zeitraum.

| Cluster | Primary → Standby | Slot | WAL-Abstand |
| --- | --- | --- | ---: |
| ciso-assistant-pg | -2 → -1 | `_cnpg_ciso_assistant_pg_1` | 0 B |
| crowdsec-pg | -2 → -1 | `_cnpg_crowdsec_pg_1` | 0 B |
| expense-pg | -2 → -1 | `_cnpg_expense_pg_1` | 0 B |
| goloom-pg | -1 → -2 | `_cnpg_goloom_pg_2` | 0 B |
| mailman-pg | -2 → -1 | `_cnpg_mailman_pg_1` | 0 B |
| mastodon-pg | -2 → -1 | `_cnpg_mastodon_pg_1` | 0 B |
| monitoring-pg | -2 → -1 | `_cnpg_monitoring_pg_1` | 0 B |
| netbox-pg | -2 → -1 | `_cnpg_netbox_pg_1` | 0 B |
| paperless-pg | -2 → -1 | `_cnpg_paperless_pg_1` | 0 B |
| roundcube-pg | -2 → -1 | `_cnpg_roundcube_pg_1` | 0 B |
| ruphish-pg | -1 → -2 | `_cnpg_ruphish_pg_2` | 0 B |

`max_slot_wal_keep_size` beträgt 2 GB, bei Mailman 8 GB und Mastodon 16 GB.
Der gesamte physische WAL-Dateibestand von 544–624 MiB pro Instanz ist davon
zu unterscheiden. Alle 22 Instanzen melden null wartende `.ready`-Dateien.

## Backups

Alle zehn täglichen CNPG-Backups sind am 08.12. erfolgreich, Mastodon gemäß
Wochenplan zuletzt am 06.12. um 02:42 UTC. Bei jedem jüngsten Backup liegt
das End-WAL auf derselben Timeline vor dem letzten erfolgreich archivierten
Primary-Segment. Das frühere NetBox-Problem mit nicht archiviertem End-WAL
ist in diesem Lauf nicht vorhanden. Ruphish hat seit dem ersten Basebackup
am 08.12. um 02:40 UTC ein Recovery-Fenster.

Von 385 aufbewahrten CNPG-Backup-CRs sind 351 completed und 34 historisch
failed, jüngster Fehlschlag am 11.11. Keine laufenden oder hängenden Backups.
Alle fünf MariaDB-Dumps liefen am 08.12. erfolgreich. Alle zwölf vorhandenen
Offsite-CronJobs und Golooms zusätzlicher Backup-Job waren zum Messzeitpunkt
seit dem letzten fälligen Termin erfolgreich; Kimai und Matomo waren für den
08.12. noch nicht fällig. Die bekannten Dateibackup-Lücken stehen weiterhin
in [Production Readiness](../PRODUCTION-READINESS.md).

Garage antwortet erreichbar mit erwartetem anonymen HTTP 403. Jobstatus,
Archivierungsstatus und erfolgreiche WAL-Uploads belegen jüngste Schreibvorgänge;
authentifiziertes Objekt-Listing, vollständige WAL-Kette und Restore wurden
nicht getestet. Backup-Erfolg allein beweist keine Wiederherstellbarkeit.

## PVC-Metrik, Verzeichnisbelegung und statische lokale PVs

Kubelet-Nutzungswerte lagen für 55 Claims vor. Höchste Inode-Nutzung:
4,14 % bei Matomo. Die Prozentwerte beziehen sich auf die gemeldete
Dateisystemkapazität, nicht auf den nominellen PVC-Request.

| Claim | Belegt / Dateisystemkapazität | Anteil |
| --- | --- | ---: |
| VictoriaMetrics | 9,755 / 19,518 GiB | 49,98 % |
| Mastodon-PG-2 | 22,807 / 62,445 GiB | 36,52 % |
| Mastodon-PG-1 | 22,791 / 62,445 GiB | 36,50 % |
| Paperless-Export | 1,689 / 4,851 GiB | 34,82 % |

Ohne aktuelle Stichprobe waren Authentik-Valkey, jitmgmt-fints, Kite und
zwei WordPress-3-Claims. Daraus allein folgt nicht, dass sie ungemountet sind.
wrk4 hat die höchste Node-Rootfs-Belegung mit 76,9 % und 8,7 GiB verfügbar.

Nach ausdrücklicher Freigabe wurde der Admin-Zugang ausschließlich lesend für
zeitlich begrenzte `du`/`df`-Messungen in vorhandenen Pods verwendet. Alle 55
aktiven Claims wurden mit vollständigen Volume-Roots gemessen. Goloom,
CrowdSec und Kimai wurden über die exakt zugeordneten vorhandenen RBD-Mounts
im CSI-Pod desselben Workers gemessen,
nach Bestätigung der RBD-Gerätezuordnung und passenden Dateisystemkapazität.
Keine neuen Pods oder Mounts, kein Durchlaufen gemeinsamer Host-Dateisysteme.

- Alle 55 `df`-Dateisystemkapazitäten stimmen bytegenau mit Kubelet überein.
- Bei vollständigen Volume-Roots beträgt der Unterschied `du` zu unmittelbar
  folgendem `df` höchstens 8 KiB. Die zunächst nur per `subPath` sichtbaren
  Verzeichnisse wurden ergänzt: CrowdSec vollständiges `du` 32 KiB gegen
  36 KiB `df`/Kubelet, Kimai 456 KiB gegen 460 KiB. Die Teilansichten waren
  jeweils 20 KiB kleiner als der vollständige Volume-Root.
- Bei 54 von 55 Claims unterscheidet sich `du` höchstens 92 KiB von Kubelet.
  VictoriaMetrics: Kubelet 10.432.876.544 B um 06:26:05 CET, `du`
  10.410.151.936 B etwa 80–110 Sekunden später (21,67 MiB bzw. 0,22 % weniger).
  Unmittelbares `df` zeigt 10.410.156.032 B, nur 4 KiB mehr als `du`.
  Der Messzeitversatz erklärt diese kleine Differenz plausibel; aus ihr folgt
  kein versteckter belegter Speicher. Die Messungen sind nicht atomar.
- Fünf ungemountete Claims bleiben ohne Verzeichnisabgleich. Keine akute
  Kapazitätsabweichung bei den aktiven Claims gefunden.

**Dedizierte Prüfung aller 60 PVs:** ausschließlich dynamische Ceph-RBD-PVs,
60 eindeutige VolumeHandles und Images; keine lokalen, hostPath-, NFS- oder
statischen CSI-PVs und kein aktiver Claim gleichzeitig auf mehreren Nodes.
Damit gibt es keine statischen lokalen PVs auf gemeinsamen Dateisystemen.
Paperless verwendet zusätzlich Inline-SMB außerhalb der PV/PVC-Statistik.

## Externe Ceph-/Proxmox-Befunde und Maßnahmenplan

Ceph: 9/9 OSDs up/in, 497/497 PGs active+clean, drei MONs im Quorum.
Rohbelegung 73,73 %, vollster OSD 1 bei 80,70 %; die aktuellen Schwellen
sind 85/90/95 % für nearfull/backfillfull/full. Rund 671 GiB geschätzte
gemeinsam begrenzte Poolreserve. `HEALTH_ERR` bleibt bestehen wegen
`AUTH_INSECURE_SERVICE_KEY_TYPE` und `AUTH_INSECURE_SERVICE_TICKETS`.
16 Service-Entities und 19 Client-Entities verwenden den alten Schlüsseltyp.
Zusätzlich bestehen gemischte Versionen 19.2.6/19.2.7, `noout` und das
bekannte MDS-Cache-Thema. Das sind keine neuen GitOps-Abweichungen.

Aktuelle BlueFS-Lesestalls und BlueStore-Slow-Ops betreffen OSD 0/1/8/10.
Jüngste verifizierte 5-Sekunden-Read-Stalls am 08.12. CET: OSD 0 01:44,
OSD 1 05:44, OSD 8 03:50, OSD 10 02:03. OSD 6 hatte eine einzelne
1.999-ms-Latenzprobe, danach dreimal 5 ms. Die wiederkehrenden I/O-Probleme
sind real, bei dieser Stichprobe ohne beeinträchtigte PG-Verfügbarkeit oder
Kubernetes-Mountfehler.

Proxmox `halbe` ist quorate mit 10/11 Stimmen (Quorum 6). Der fehlende
Knoten ist `pve2`, laut Betriebsdokumentation geplant abgeschaltet und im
Rückbau; nicht starten. cloud65 hatte einen verifizierten Linkaussetzer
zu cloud64 von etwa einer Sekunde um 05:50 CET, cloud67 Retransmit-Bursts.
Bei der Nachprüfung waren alle Links außer zum abgeschalteten pve2 verbunden.

### Externe MariaDB-Replica db12

Grafanas `db12 replica not healthy` steht seit 06.12. 22:09 CET auf
Alerting/NoData. Das ist ein echter Betriebsfehler: db12 hat auf der
Datenträgerpartition für `/var/lib/mysql` null verfügbare Bytes (100 %),
bei nur 2 % Inode-Nutzung. Die Partition umfasst 41,6 GiB; der Datadir belegt
37,4 GiB, davon etwa 28,3 GiB in 37 lokalen Binlogs. Die eingestellte
Binlog-Retention ist zehn Tage, eine Gesamtgrößenbegrenzung fehlt.

Das MariaDB-Journal bestätigt den Abbruch des SQL-Replikationsthreads am
06.12. 21:04:04 UTC wegen ENOSPC beim Schreiben von Binlog-Cache/Binlog für
`nextcloud_restore_test.oc_filecache`. Ein externer Nextcloud-Restore-Test
auf db11 lief davor mit normal aktiviertem Binlogging. Letzter beobachteter
ENOSPC: 07.12. 21:14:50 UTC. Selbst lokale SQL-Anmeldungen auf db12 scheitern
inzwischen mit `Too many connections`; 152 lokale Socket-Sitzungen bei
`max_connections=151`, keine TCP-3306-Verbindung. MariaDB und Telegraf laufen,
Telegraf kann dadurch keine Replikationswerte liefern.

db11 ist erreichbar und gesund (14 Verbindungen, eine aktive, bisheriges
Maximum 41); dort existiert kein verbundener Binlog-Empfänger für db12.
Das von db12 zuletzt referenzierte Quellbinlog `mariadb-bin.000038` liegt
auf db11 noch vor. db12 stoppte bei Position 344 und GTID
`0-11-23665878`, db11 lag bei `0-11-23913025` (247.147 Sequenznummern weiter).
Das ist kein zeitlich gemessener Replikations-Lag. Weder Binlogs noch die
Restore-Testdaten wurden gelöscht und keine Threads/Dienste neu gestartet.

1. GitOps: Sentinel-Fix in PR #564 nach vollständiger CI gemergt; ArgoCD meldet
   `infra-monitoring` Healthy/Synced bei `5d1ebed`. Die Live-VMRule enthält den
   neuen Vergleich; der Operator bestätigt Generation 2 als angewendet.
   vmalert lud die Regeln um 06:28:23 CET erfolgreich neu. Die direkte
   Rules-API bestätigt um 06:31:15 CET `state=inactive`, `health=ok`, keinen
   Auswertungsfehler und null Treffer für `CNPGWalArchivingStuck`.
2. **db12 priorisiert separat reparieren:** Datenträger/Dateisystem aus der
   Infrastrukturverwaltung nicht löschend erweitern, freien Platz und
   Verfügbarkeit des benötigten Quellbinlogs erneut prüfen; dann den
   festgefahrenen Replica-Dienst kontrolliert wiederherstellen und beide
   Replikationsthreads, GTID-Aufholung sowie Monitoring bestätigen. Binlog-
   Größenbudget/Retention gegen Recovery-Anforderungen prüfen; im externen
   Ansible-Restore-Test sind transiente Testschreibvorgänge über
   [MR !4](https://gitlab.jit-creatives.de/jit/ansible/-/merge_requests/4) nach
   grüner CI und unabhängigem Review von der Binlog-Erzeugung ausgenommen
   (`--init-command='SET SESSION sql_log_bin = 0'` für jede schreibende Verbindung).
   Diese Prävention ist gemergt, aber noch nicht ausgerollt. Acht simulierte
   Erfolgs-/Fehlerabläufe, Shell- und Ansible-Syntaxprüfungen waren erfolgreich.
   Keine GTIDs überspringen oder Binlogs ungeprüft löschen. Dafür wurde kein
   mutierender Betriebseingriff ausgeführt.
3. Ceph-Betrieb: Patchstand vereinheitlichen, CephX-Schlüssel/Tickets nach
   geprüftem Kompatibilitäts- und Rollbackplan härten; OSD-/BlueFS-Stalls und
   Gerätegesundheit untersuchen, `noout` gegen Wartungsbedarf prüfen.
4. Proxmox-Betrieb: pve2-Rückbau und Voting-/Monitoring-Soll gemeinsam
   abschließen; wiederkehrende Corosync-Aussetzer prüfen. Keine Stimmen oder
   laufenden Dienste bei dieser Inspektion ändern.
5. Notifications: Signal-Bridge-Timeout und Empfängerzustellung separat
   prüfen; für einen Testversand ist eine ausdrückliche Freigabe nötig.
6. Storage-/Backup-Abnahme: Verzeichnisabgleich der aktiven Claims ist nach
   Freigabe abgeschlossen; authentifizierten Objektbestand und isolierten
   Restore weiterhin separat prüfen.

## Zugriff und Grenzen

Die ersten ausschließlich lesenden Abzüge einschließlich SQL und Kubelet-Stats
liefen mit der vorhandenen Kubeconfig, bevor deren Admin-Identität erkannt
wurde. Danach wurde auf `hermes-readonly:hermes` auf hermes01 und den
Grafana-Viewer-Datenquellenproxy gewechselt. Nach menschlicher Freigabe folgten
die oben dokumentierten lesenden Admin-Messungen und die direkte Regelabfrage
per GET-Serviceproxy. Es wurden keine Kubernetes-
Secrets ausgelesen und keine manuellen Ressourcen- oder SQL-Änderungen ausgeführt.

Der Regel-Fix wurde direkt aus der geänderten YAML gegen VictoriaMetrics
mit synthetischen Vektoren geprüft: Fehler-/Erfolgsalter (-1,200) ohne Treffer,
(0,200) und (600,1200) mit Treffer, (900,1200) und (100,50) ohne Treffer.
Der korrigierte Ausdruck lieferte gegen die aktuellen Live-Metriken keinen
Treffer. Damit bleiben frische echte Fehler erkennbar, auch bei Alter null.
`nix develop --command just validate` und die unabhängige Regel-/Storage-Prüfung
waren erfolgreich. CI inklusive Installations-/Upgrade-Tests und die
Merge-Queue-Prüfungen waren erfolgreich; der Fix ist durch ArgoCD angewendet.
