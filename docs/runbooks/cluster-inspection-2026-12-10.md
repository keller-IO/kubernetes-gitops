# KellerIO-Clusterinspektion vom 10.12.2026

Lesende Momentaufnahme am Morgen des 10.12.2026, Git-Soll `d020d52`.
Die 48-Stunden-Alarmabfrage umfasst ungefähr 08.12. 06:41 bis 10.12. 06:41.
Alle Zeitangaben sind UTC. Die Kubernetes-Prüfung verwendete den Kubernetes-MCP
und für Ressourcen außerhalb seiner Rolle den verifizierten ServiceAccount
`hermes-readonly:hermes` auf hermes01. Die Abfragen liefen lesend. Es wurden
keine Clusterressourcen, Backup-Läufe oder Benachrichtigungen ausgelöst.

## Soll/Ist

| Bereich | Befund |
| --- | --- |
| Nodes | 8/8 Ready. Talos v1.14.6 auf Canary cp3, v1.14.4 auf den übrigen Nodes. Keine Memory-, Disk- oder PID-Pressure und kein Cordon. |
| ArgoCD | 49/49 Healthy und Synced. 45 Apps auf `d020d52`, vier auf separaten Quellrevisionen. |
| Workloads | 70 Deployments, 16 StatefulSets und 8 DaemonSets erreichen die Sollbereitschaft. 178 vollständig bereite laufende und 84 abgeschlossene Pods. |
| Jobs | 91/91 vorhandene Jobs abgeschlossen. Von 31 CronJobs sind Renovate und der Staging-Rechnungslauf bewusst suspendiert. Die anderen 29 melden einen letzten erfolgreichen Lauf. Kein CronJob hat einen aktiven Lauf. |
| Zertifikate | 52/52 Ready mit aktueller `observedGeneration`. Kein Ablauf innerhalb von 14 Tagen. |
| PostgreSQL | 11/11 CNPG-Cluster mit je zwei bereiten Instanzen und `ContinuousArchiving=True`. |
| MariaDB | 5/5 CRs Ready. Die Einzelinstanzen haben keine konfigurierte Replikation. |

Die einzige Warnung unter 120 sichtbaren Kubernetes-Events war ein HTTP 503
auf Ruphishs Readiness-Endpunkt um 06:26:53. Der Pod war bei der Prüfung
bereits wieder Ready, ohne weiteren Neustart nach den vier Start-Neustarts
am 07.12. Das Pod-Log belegt keine Ursache für den späteren 503. Die aktuelle
Talos-Verteilung passt zum Versionsziel und Opt-in des
[GitOps-Plans](../../infrastructure/base/system-upgrade-controller/talos-plan.yaml). Die
Upgrade-Plan-CRs waren mit dem Lesezugang nicht abfragbar.

## Monitoring und Notifications

Um 06:41 waren 83/83 Scrape-Serien erreichbar. Nur `Watchdog` war aktiv,
mit erwartetem Routing an den Null-Empfänger. Es gab keine aktiven oder
ausstehenden Alertmanager-Silences.

- In den vorhergehenden 48 Stunden feuerten am 08.12. gegen 12:49–12:54
  kurzzeitig 14 AlertingRulesError- und 12 RecordingRulesError-Instanzen.
  Drei kritische Alarme zu VMSingle-Erreichbarkeit, verlorenen
  Remote-Write-Daten und Queue-Kapazität erreichten nur Pending.
  Es gab keine gespeicherten `firing`-Samples für kritische Alarme. `InfoInhibitor`
  trat kurzzeitig auf und wurde erwartungsgemäß an den Null-Empfänger geroutet.
  Wegen der verworfenen Remote-Write-Zeilen ist die Alarmhistorie nicht lückenlos.
- vmalert verzeichnete 123 Auswertungsfehler, 28 verpasste Regelauswertungen
  und 24 verworfene Remote-Write-Zeilen. Die Auswertungsfehler konzentrierten
  sich am 08.12. um 12:44, 12:48–12:49 und 15:22–15:23. In den letzten
  sechs Stunden gab es keine Auswertungsfehler. VMSingle und Roundcube-PG
  hatten je mindestens einen fehlgeschlagenen Scrape und waren wieder Up.
- VMSingle erreichte seine acht parallelen Suchslots. 2.201 Zugriffe trafen
  das Parallelitätslimit, der Queue-Timeout-Zähler blieb unverändert. Logs
  zeigen gleichzeitig langsame Anfragen und Client-Timeouts auch bei Scrapes
  und Writes. Die Ursache des Stalls bleibt offen.
- Alertmanager zählte in 48 Stunden vier E-Mail-Benachrichtigungen und
  null fehlgeschlagene E-Mail-Benachrichtigungen. vmalert meldete keine
  Sendefehler. mx02 bestätigt vier Annahmen und LMTP-Übergaben mit `250 Ok`
  an die Liste `jit-list` am 08.12. gegen 12:50 und 12:55. Die Zustellung
  an einzelne Listenmitglieder wurde nicht geprüft. ArgoCD-Notifications
  sind in Git deaktiviert.
- Das externe Grafana meldete 56/56 Regeln mit Health OK und alle acht
  KellerIO-Regeln inaktiv. Corosync-, pve2- und Ceph-Alarme waren aktiv.
  Zwei externe Corosync-Mailbatches scheiterten am 09.12. gegen 16:26
  im ersten Zustellversuch mit SMTP-Read-Timeout auf Port 587. Der
  STARTTLS-Handshake war bei der Nachprüfung erfolgreich. Die Auswertung dieses
  Kanals beruht auf aktuellen Regelzuständen und dem Zustellungsjournal,
  weil die Historien-API nicht verfügbar war. Im 48-Stunden-Journal
  erschienen keine Signal-Zustellfehler; das beweist keine erfolgreiche Zustellung.

## Backups und Replikation

Die zehn täglichen CNPG-Basisbackups waren am 10.12. zwischen 02:00 und
02:55 abgeschlossen. Mastodons Wochenbackup war zuletzt am 06.12. um 02:43
abgeschlossen. Unter 386 aufbewahrten Backup-CRs waren 352 abgeschlossen und
34 historisch fehlgeschlagen. Der jüngste Fehlschlag war Goloom am 11.11.,
kein Backup war in Arbeit. Für alle elf jüngsten Backups lag das End-WAL
auf derselben Timeline vor einem danach erfolgreich archivierten
Primary-Segment. Damit ist der zuvor beobachtete NetBox-End-WAL-Rückstand
beim jüngsten Backup nicht sichtbar.

Fünf MariaDB-Dumps liefen am 10.12. erfolgreich mit S3-Upload und Exitcode 0.
Alle 13 Offsite-Datei-Jobs liefen planmäßig durch. Elf protokollierten
Objekte im Garage-Zielpfad. NetBox-Medien und CISO-Evidence meldeten jeweils
an allen drei sichtbaren Tagen vom 08.–10.12. null Objekte und keine
Übertragung. Ein unabhängiger Abgleich mit den Quellen bleibt offen.
Erfolgreiche Jobs und WAL-Uploads belegen jüngste Schreibvorgänge.
Ein authentifiziertes Objekt-Listing, die vollständige WAL-Kette und
ein Restore wurden bei dieser Prüfung nicht verifiziert.

Die CNPG-Metriken erfassten alle 22 Instanzen. Jede der elf Primaries hatte
einen aktiven physischen persistenten Slot mit 0 B zurückgehaltenem WAL.
Auf den Standbys und in den übrigen erfassten Slot-Kategorien gab es keine
persistent angelegten Slots. Temporäre Slots und `wal_status` werden von
dieser Abfrage nicht erfasst. Der größte gemessene aktuelle Replay-Lag lag
bei rund 12 ms. Über 48 Stunden lagen der größte Slot-WAL-Abstand
und Replay-Abstand unter 16 MiB. Der höchste zeitliche Replay-Lag
betrug 10,813 s. Sieben kurz inaktive Slots erholten sich jeweils in
höchstens etwa vier Minuten.

## Speicher

60/60 PVCs und PVs waren Bound. Alle 60 PVs sind dynamisch provisionierte
Ceph-RBD-Volumes mit eindeutigen Handles und Images. Die PV-Spezifikationen
enthalten keine lokalen, hostPath-, NFS- oder statischen CSI-PVs. Alle 55
VolumeAttachments waren fehlerfrei, alle sechs Snapshots und zugehörigen
Contents bereit. Paperless verwendet zusätzlich Inline-SMB.

Für 55 Claims lagen Kubelet-Nutzungswerte vor. Die höchste
Dateisystembelegung lag bei 52,9 % für VictoriaMetrics.
Ohne Stichprobe waren `authentik/data-authentik-valkey-0`,
`jitmgmt/jitmgmt-fints`, `kite/kite-storage` sowie
`wordpress-3/data-wordpress-mariadb-0` und `wordpress-3/wordpress`.
Das Fehlen einer
Metrik belegt für sich keinen ungenutzten Claim. Neue `du`-Messungen wurden
nicht durchgeführt: Die vorhandenen Lesezugänge erlauben keinen Zugriff auf
die Volume-Verzeichnisse. Der letzte vollständige Abgleich von 55 aktiven Claims
ist in der [Inspektion vom 08.12.](cluster-inspection-2026-12-08.md) dokumentiert.
Die höchste Node-Rootfs-Belegung hatte wrk4 mit rund 77 % und 8,69 GiB verfügbar.

## Externer Betrieb und Abnahme

**Ceph (P2).** Neun von neun OSDs waren up/in, alle 497 PGs active+clean.
Die Rohbelegung lag bei 74,22 %, OSD 1 bei 81,11 % (nearfull-Schwelle 85 %).
Der Kubernetes-Pool belegte 135 GiB bei rund 652 GiB `MAX AVAIL`. `HEALTH_ERR` besteht
wegen alter CephX-Service-Schlüssel und -Tickets. Zusätzlich bestehen
gemischte Versionen 19.2.6/19.2.7, `noout` und wiederkehrende
BlueStore-/BlueFS-Stalls. BlueFS meldete blockierte DB-Lesezugriffe
auf OSD 1 und 10. Acht PGs des Kubernetes-Pools lagen auf OSD 1.
Auf OSD 1 erreichte die Latenz am 08.12. um
12:45–12:50 etwa 21,7 s und um 15:19–15:23 etwa 18,9 s. Das überlappt
mit den VictoriaMetrics-Aussetzern. Ein kausaler Nachweis für einzelne
Timeouts fehlt.

Der Ceph-Betrieb korreliert OSD-/BlueFS-Logs, Gerätegesundheit und
Pool-/Client-I/O und prüft das Kapazitätsbudget von OSD 1 gegen
Recovery und Backfill. CephX-Migration und Patchstand werden separat
mit Client-Kompatibilitätsprüfung und Rückfallplan vorbereitet. Abnahme
sind 497 PGs active+clean bei ausreichender Reserve und stabilem
Client-I/O sowie abgearbeitete CephX-Warnungen. Der Zweck von `noout`
wird vor einer Änderung mit der laufenden Wartung abgeglichen.
Nach der I/O-Nacharbeit mindestens 24 Stunden ohne neue vmalert-Auswertungsfehler
oder Remote-Write-Verluste bestätigen; die Suchparallelität nicht ohne
Speicher- und Lastmessung erhöhen.

**Proxmox und Corosync (P2).** `halbe` war um 06:43 mit 10/11 Stimmen bei
benötigten sechs Stimmen quorate. `pve2` (ID 9, 192.168.2.9) war der
fehlende Knoten. Er ist laut [Betriebsstand vom 08.12.](cluster-inspection-2026-12-08.md#externe-ceph-proxmox-befunde-und-maßnahmenplan)
geplant ausgeschaltet und im Rückbau. Die geprüften Links waren zum Messzeitpunkt bis auf pve2
verbunden. Auf cloud67 wurden um 06:33:30 und 06:38:19 Retransmits
protokolliert. cloud65 verzeichnete um 06:38:18–19 einen kurzen Linkaussetzer
zu `pve`. Das externe Monitoring zeigt die vorübergehenden Alarme für
cloud59, cloud65 und cloud67. Der Proxmox-Betrieb gleicht den geplanten pve2-Rückbau mit
Inventar, Ressourcen und Voting-Soll ab und korreliert die realen Linkereignisse
mit Switch- und Host-Fehlerzählern. Abnahme sind ein dokumentiertes
Mitgliedschafts-Soll, ein stabiles Quorum und 24 Stunden ohne neue Aussetzer
auf den verbliebenen Links. Votes und Mitgliedschaft bleiben bis zur
geprüften Rückbauplanung unberührt.

**Externe Alarmzustellung (P2).** Der Grafana-/Mailbetrieb korreliert die
SMTP-Timeouts mit dem Relay-Journal und bestätigt nach freigegebenem Test
die Annahme am Relay und die Zustellung beim Testempfänger.

**Externe MariaDB-Replica db12.** Der Befund vom 08.12. ist aktuell
aufgelöst. Die Datenpartition hat rund 28 GiB frei (32 % belegt) und
Monitoring meldet `replica_ok=1`. I/O- und SQL-Thread laufen, der
Replikations-Lag lag bei 0 s, beide Fehlernummern bei 0.

**Wiederherstellbarkeit.** Der Backup-Betrieb vergleicht die zwei leeren
Datei-Zielpfade mit den jeweiligen Quellen und verifiziert bei der nächsten
Restore-Abnahme Garage-Objekte, End-WAL und einen isolierten Restore. Die
bekannten Dateibackup-Lücken stehen in [Production Readiness](../PRODUCTION-READINESS.md).

Die externen Betriebsaufgaben liegen außerhalb dieses GitOps-Repositories.
Diese Bestandsaufnahme setzt keine Produktionsänderung um.

## Wiederholbarer Lesezugang

Die zusätzliche API-Prüfung lief von `cfgmgmt01` über SSH auf
`192.168.23.37` (hermes01), dort mit `sudo -u hermes -H kubectl`.
`auth whoami` bestätigte `system:serviceaccount:hermes-readonly:hermes`;
Secret-Listing und Pod-Erstellung waren verboten. Die Kubeconfig blieb auf
dem Host. Dieser Zugang erlaubt zusätzliche Statusabfragen, aber keine
neuen `du`- oder SQL-Messungen per Pod-Exec. Temporäre Slots und `wal_status`,
die vollständige WAL-Kette und Wiederherstellbarkeit bleiben ungeprüft.
