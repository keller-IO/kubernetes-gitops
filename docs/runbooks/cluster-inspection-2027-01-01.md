# Clusterinspektion 01.01.2027

Lesende Bestandsaufnahme ab 07:10 UTC gegen `main`
`0f1712e61026f54d010cb41532403a5945dda8fb`. Kubernetes-MCP,
verifizierter ServiceAccount `hermes-readonly:hermes` auf hermes01 und
Grafana-Viewer-Datenquellenproxy wurden verwendet. Keine Live-Ressourcen,
Backup-Läufe oder Testbenachrichtigungen wurden ausgelöst.

Ab 07:44 UTC folgte nach ausdrücklicher Nutzerfreigabe die enge Ausnahme für
die lokale Admin-Kubeconfig: ausschließlich lesende `du`/`df`-Kommandos und
SELECT-Abfragen mit `default_transaction_read_only=on` per Pod-Exec. Die
Nachkontrolle bezieht sich auf den gemergten Sollstand `6a93f54`.

## Soll/Ist

| Bereich | Verifizierter Stand |
| --- | --- |
| Nodes | 8/8 Ready; keine Memory-, Disk-, PID- oder Netzwerk-Pressure. Talos v1.14.8 auf Canary cp3, sonst v1.14.4, Kubernetes v1.36.0. |
| ArgoCD | 49/49 Healthy/Synced. Root und die Anwendungen dieses Repositories melden den unabhängig abgefragten `main`; externe Quellen haben eigene Revisionen. |
| Workloads | 70 Deployments, 16 StatefulSets und 8 DaemonSets bereit; 178 laufende Pods bereit. 79 Completed, 19 historische Error-Pods, keine Pending-Pods. |
| Jobs | 121 Jobs, keiner aktiv oder in Löschung. 30 terminale Fehlschläge vom 27.–28.12.; spätere Läufe der betroffenen Familien erfolgreich. |
| CronJobs | 32, keiner aktiv; Renovate und Staging-Rechnungslauf bewusst pausiert. Wochenläufe zeitlich passend, tägliche Läufe erfolgreich. |
| Zertifikate | 53/53 Ready, kein Ablauf innerhalb 14 Tagen. Frühestes Ende Netbox am 31.01.2027 08:38 UTC, Erneuerung ab 01.01. 08:38 UTC vorgesehen. |
| PV/PVC | 60/60 Bound, keine Löschung oder Resize-Differenz; 55 VolumeAttachments erfolgreich, keine Doppelzuordnung. |
| CNPG | 11 Cluster mit je 2/2 Instanzen bereit und ContinuousArchiving True. |
| Backups | Zehn tägliche CNPG-Backups, fünf MariaDB-Backups und 13 Datei-/Offsite-Familien am 01.01. erfolgreich. Mastodons Wochenbackup vom 27.12. planmäßig aktuell. Keine laufenden/blockierten CNPG-Backups. |

## Bestätigter Ingressfehler und GitOps-Fix

Von 72 Ingress-Hosts akzeptierten 71 den TLS-Handshake mit verifizierter
Vertrauenskette. `phonebook.jit.services` scheiterte mit
`TLSV1_UNRECOGNIZED_NAME`. Der Live-Ingress hat keine `spec.tls` und keine
Issuer-Annotation; HTTP erreicht die Anwendung (`/` liefert deren 404).
Die vorhandene SSL-Redirect-Annotation allein stellt kein Zertifikat bereit.

Der in [PR #612](https://github.com/keller-IO/kubernetes-gitops/pull/612)
gemergte Fix ergänzt `cert-manager.io/cluster-issuer: letsencrypt-prod`, den
bestehenden Host unter `spec.tls` und das Secret `phonebook-tls`. Host,
Backend und unterdrückte Access-Logs bleiben erhalten. Renderprüfung,
`just validate` mit 889 gültigen Ressourcen, PR-CI, Merge-Queue-CI und der
unabhängige Subagent-Review waren erfolgreich. ArgoCD synchronisierte
`6a93f54` um 07:37:10 UTC; das Zertifikat ist seit 07:39:21 Ready und gilt bis
01.04.2027 06:40:48 UTC. Um 07:41:28 bestätigte ein normaler Hostname-Aufruf
den vertrauenswürdigen TLS-1.3-Handshake mit passendem SAN, HTTP-301 auf HTTPS
und die erwartete Anwendungsantwort 404 für `/`. Keine Phonebook-Tokens oder
Kontaktdaten wurden abgefragt. Abschließend waren wieder 49/49 Anwendungen
Healthy/Synced. Ein Revert des Ingress-Diffs würde den bisherigen TLS-Fehler
wiederherstellen.

Die DNS-01-Ausstellung zeigte das bekannte
[Wildcard-/Negativcache-Problem](../learnings/wildcard-dns01-empty-non-terminal.md).
Nach Challenge-Cleanup lieferten alle vier autoritativen Server und 1.1.1.1
wieder A-Antworten. Der interne Resolver `192.168.2.10` lieferte um 07:42 UTC
noch NODATA mit etwa 58 Minuten verbleibender Negativ-TTL. Es wurde kein Cache
geleert. Ein expliziter A-Eintrag beim DNS-Provider bleibt die dauerhafte
Absicherung für diesen Namen; Provider-/Resolverkonfiguration wurde nicht geändert.
Die erneute Abfrage am 01.01. um 13:28 UTC bestätigte auch auf diesem internen
Resolver wieder `phonebook.jit.services A 192.168.2.246`; die Cache-Nachwirkung
ist aufgelöst. Die Direktmessungen unten stammen weiterhin aus dem Messfenster
am Morgen, nicht aus einer erneuten vollständigen Clusteraufnahme am Nachmittag.

## Storage, WAL und historische Ausfälle

Alle 60 live gelesenen PVs verwenden Ceph-RBD (`rbd.csi.ceph.com`, RWO,
`ceph-rbd`) mit 60 unterschiedlichen volumeHandles. **Keine lokalen,
hostPath-, NFS- oder anderen statischen PVs auf gemeinsamen Dateisystemen.**
Damit besteht aktuell kein entsprechender lokaler PV-Verzeichnisfall.
Alle sechs aufbewahrten VolumeSnapshots und Contents sind readyToUse;
das ist kein Restore-Nachweis.

In der ersten Metrikaufnahme lieferten 55 Claims Kubelet-Nutzungswerte. Höchste Belegung etwa
47,5 % bei VMSingle, danach Mastodon-Datenbanken 37,0 % und Paperless-Export
36,8 %. Im 48-Stunden-Verlauf lag der höchste gemessene PVC-Füllstand bei
53,2 %. Das höchstbelegte Node-`/var` liegt bei etwa 75,7 % auf wrk1.
Vier Claims haben keinen aktuellen Pod-Mount: Authentik-Valkey, Kite,
WordPress-3 alte MariaDB und alter WordPress-Claim. Jitmgmt-fints ist nur in
behaltenen abgeschlossenen Jobs referenziert. Nichts wurde gelöscht;
Aufbewahrung und Sicherung vor einer Bereinigung klären.

Alle 22 CNPG-Exporter sind erreichbar, ohne Collection-Fehler. Die Metriken
zeigen elf aktive physische persistente Slots, je einen pro Primary,
aktuell jeweils 0 B WAL-Rückstand und elf verbundene Streaming-Replikate.
Alle 22 Instanzen melden 0 wartende WAL-Archivdateien; in 48 Stunden stieg
kein Archivierungsfehlerzähler. Der größte Slot-Rückstand blieb unter 16 MiB.
Vier Slots waren zeitweise inaktiv und haben sich erholt. Replay-Lag-Metriken
zeigten vorübergehende Spitzen, aktuell 0 s; die historische Maximalzahl
allein beweist keine gleich lange Replikationsunterbrechung.
Paperless meldete zeitweise bis 588 s, Mailman bis 3.636 s. Gegenprobe im
30-s-Verlauf: die Primary-seitigen Replay-Byte-Abstände waren während dieser
Episoden 0; die Sekundenmetrik erholte sich, zuletzt Paperless am 01.01.
05:44:30 UTC. Standby-Logs enthalten einzelne erfolglose Archiv-Restore-
Anfragen, aber keine belegte dauerhafte Wiederholungsschleife. Ursache und
Verhalten zwischen den Stichproben sind damit nicht geklärt; bei Wiederholung
beide Replikationssignale und den tatsächlichen WAL-Receiver gemeinsam prüfen.

Fünf Datenbank-Pods haben 39–46 kumulative Neustarts. Ihre vorherigen
Container endeten am 28.12. 07:33–07:38 UTC mit CNPGs
`Not enough WAL disk space, avoid starting PostgreSQL`. Das ist der bereits
in PR #607 behandelte Garage-/WAL-Vorfall. Die zwölf PVCs der sechs dort
vergrößerten Cluster haben live jeweils 20 GiB; keine weitere Vergrößerung
ist aus dieser Prüfung begründet. Neueste Logs zeigen keine WAL-Platzfehler.
Alle 13 heutigen Dateibackup-Pods endeten mit Exit 0; die alten Fehler-Pods
vom 28.12. belegen keinen aktuellen Backupstau.

## Alerts und Notifications

Alarmhistorie: 30.12.2026 07:19 bis 01.01.2027 07:19 UTC, 60-s-Abtastung.
Aktuell und im gesamten Fenster war Watchdog der einzige `firing`-Alarm
der Kubernetes-Datenquelle. 56 andere Serien aus elf Alarmnamen erreichten
kurzzeitig `pending`, unter anderem Replikation/Slots, Pod-/Deployment-
Bereitschaft, Node-I/O, Scrapes und Remote Write. Diese Zustände waren bei
der Momentaufnahme aufgelöst. Die Abtastung ist kein vollständiges
Alertmanager-Ereignisjournal.

83/83 Scrape-Targets sind up. vmalert meldet in 48 Stunden keine neuen
Regel-, Sende- oder Remote-Write-Fehler und keine verworfenen Zeilen.
vmagent zählt drei Remote-Write-Fehler mit drei Wiederholungen, keine
verworfenen Samples und aktuell 0 B wartende Daten. Das passt zu den
Verbindungsabbrüchen vom 31.12. in den Logs. VMSingle protokolliert weiterhin
langsame Abfragen: 166 Warnungen über 5 s im verfügbaren Ausschnitt des
48-h-Fensters, maximal 14,266 s. Ohne Ursachenmessung keine pauschale
Timeout-/Concurrency-Erhöhung.

Alertmanager zählt im Fenster 0 Benachrichtigungsversuche und 0 endgültige
Fehler. Das ist bei ausschließlich an den Null-Empfänger geroutetem Watchdog
plausibel und kein Ende-zu-Ende-Zustellungsnachweis. ArgoCD-Notifications sind
bewusst deaktiviert; kein fehlender Notifications-Pod zu reparieren.

Die externe Grafana-Regel-API meldet bei frischer Auswertung 07:18–07:19 UTC
und Health OK `Ceph health is not OK` und `Proxmox node missing from Corosync`
als firing, `Corosync node without active links` als pending. Diese externen
Probleme bleiben offen. Ceph-Kapazität/Redundanz und betroffene Geräte erneut
lesend prüfen; Corosync-Mitgliedschaft mit dem bekannten pve2-Rückbau
abgleichen. Die [Inspektion vom 29.12.](cluster-inspection-2026-12-29.md)
beschreibt die bisherigen Befunde. Stimmen, Flags und Alarmschwellen nicht
zur Unterdrückung dieser Signale ändern.

Frische, nicht aggregierte Viewer-Messwerte um 07:27 UTC bestätigten Ceph
HEALTH_ERR bei 9/9 OSD up/in und 497/497 PGs active+clean, 0 remapped.
Rohbelegung 75,58 %, OSD 1 bei 83,02 % mit etwa 162 GiB frei, gegenüber der
85-%-Nearfull-Schwelle. Aktuelle Commit-/Apply-Latenzen höchstens 5 ms;
CephX-Schlüssel-/Ticketfehler, historische Slow-Ops, Versionsmix und
MDS-Cache-Warnung bestehen. Corosync war mit 10 von 11 erwarteten Stimmen
quorate; die spätere Metrik zeigte keine fehlenden aktiven Links. Das ersetzt
weder einen geprüften Mitgliedschaftsrückbau noch die separate Ceph-Nacharbeit.

## Freigegebener direkter PVC-Abgleich

Alle 55 aktuell gemounteten Claims wurden an ihrer vollständigen Volume-Wurzel
mit `du -skx` und `df -Pk` gemessen. Node, konsumierende Pod-UID, PV und
VolumeAttachment wurden zugeordnet. Bei CrowdSec und Kimai mit reinen
`subPath`-Mounts sowie beim werkzeugarmen Goloom-Image wurden vorhandene
RBD-CSI-Nodeplugin-Mounts verwendet. Es wurden keine Pods oder Mounts angelegt.

Die Messung lief am Morgen zwischen zeitnahen Kubelet-Abfragen davor/danach.
Ein Review fand zunächst eine falsche Frischeberechnung aus dem
Instant-Query-Auswertungszeitpunkt. Diese Kennzeichnung wurde korrigiert:
Ein retrospektiver Audit mit `time() - tlast_over_time(metric[5m])` im
1-s-Raster ordnete alle 580 Werte aus 55 Haupt- und drei Kontrollmessungen
nach Namespace, PVC und gespeicherter Abfragezeit zu. Tatsächliches
Sample-Alter 0,097–29,918 s, keine fehlende Zuordnung, innerhalb der
60-s-Prüfgrenze. Die ursprünglichen Snapshots sind separat erhalten.

Bei allen 55 Volumes entspricht die Dateisystemkapazität aus `df` exakt der
Kubelet-Kapazität. 53/55 `du`/`df`-Vergleiche, 54/55 `df`/Kubelet-Vergleiche
und 52/55 `du`/Kubelet-Vergleiche liegen innerhalb von 5 MiB.

| PVC | du minus df | df minus Kubelet | Kontrollmessung |
| --- | --- | --- | --- |
| mailman/mailman-pg-2 | −16,004 MiB | 0 B | identische Differenz |
| paperless-ngx/paperless-pg-2 | −32,004 MiB | 0 B | identische Differenz |
| monitoring/VMSingle, Wiederholung | −0,004 MiB | +8,063 MiB | Belegung wächst zwischen Messungen |

Die beiden Datenbank-Differenzen belegen keine falsche Kubelet-Belegung:
`df` und Kubelet stimmen jeweils überein. Die Ursache des geringeren
`du`-Werts ist nicht bestimmt. Bei VMSingle sind die Differenzen mit
zeitversetzten Messungen bei laufenden Schreibvorgängen vereinbar; eine
Ursache ist damit nicht bewiesen. Daraus folgt kein Resize oder Neustart.

Ungemessen bleiben fünf aktuell ungemountete Claims:
`authentik/data-authentik-valkey-0`, `jitmgmt/jitmgmt-fints`,
`kite/kite-storage`, `wordpress-3/data-wordpress-mariadb-0` und
`wordpress-3/wordpress`. Sie wurden nicht künstlich eingehängt.
Die privaten Messdaten einschließlich Zuordnung und Wiederholungen liegen
unter `/tmp/keller-inspection-20270101/direct-pvc/`.

## Freigegebene direkte SQL-Nachkontrolle

Alle 22 Instanzen wurden erfolgreich mit SELECT-Abfragen geprüft. Jede
Verbindung bestätigte `default_transaction_read_only=on` und
`transaction_read_only=on`. Elf Instanzen sind Primary, elf Standby. Die
Abfrage erfasste sämtliche Slots einschließlich temporärer und logischer
Slots, ohne den Filter der Exporterabfrage.

| Namespace | Physischer Slot auf der Primary | Aktiv / wal_status | Zurückgehaltenes WAL | Timeline |
| --- | --- | --- | --- | --- |
| ciso-assistant | `_cnpg_ciso_assistant_pg_1` | ja / reserved | 0 B | 4 |
| crowdsec | `_cnpg_crowdsec_pg_1` | ja / reserved | 0 B | 6 |
| expense-tracker | `_cnpg_expense_pg_1` | ja / reserved | 0 B | 4 |
| goloom | `_cnpg_goloom_pg_2` | ja / reserved | 0 B | 3 |
| mailman | `_cnpg_mailman_pg_1` | ja / reserved | 0 B | 6 |
| mastodon | `_cnpg_mastodon_pg_1` | ja / reserved | 0 B | 5 |
| monitoring-db | `_cnpg_monitoring_pg_1` | ja / reserved | 0 B | 4 |
| netbox | `_cnpg_netbox_pg_1` | ja / reserved | 0 B | 2 |
| paperless-ngx | `_cnpg_paperless_pg_1` | ja / reserved | 0 B | 4 |
| roundcube | `_cnpg_roundcube_pg_1` | ja / reserved | 0 B | 4 |
| ruphish | `_cnpg_ruphish_pg_1` | ja / reserved | 0 B | 2 |

Keine logischen oder temporären Slots, keine Slots auf Standbys. Alle elf
Receiver und Primary-seitigen Replikationsverbindungen sind `streaming`,
Replikation jeweils `async`. In allen elf Abfragen beträgt der Abstand von
aktueller Primary-LSN zur Replay-LSN 0 B. Zwei nicht-NULL-Replay-Lags liegen
bei rund 23,9 ms (CrowdSec) und 7,6 ms (Ruphish); die anderen neun sind NULL
und werden nicht als 0 s interpretiert.

`safe_wal_size` ist überall positiv, mindestens 2.163.811.096 B. Die
konfigurierten `max_slot_wal_keep_size`-Werte sind PostgreSQL-GUC-Angaben:
`2GB`, bei Mailman `8GB`, bei Mastodon `16GB`. Die Reserve wurde anhand der
Rohwerte in Bytes geprüft, nicht aus gerundeten GB-Angaben abgeleitet.

Checkpoint-Timeline von Primary und Standby, empfangene Timeline, Timeline
des jüngsten Backup-End-WAL und zuletzt archivierten WAL stimmen bei allen
elf Clustern überein. Das zuletzt archivierte Segment liegt jeweils auf
oder hinter dem End-WAL des jüngsten abgeschlossenen Backups. Alle 22
`pg_wal/archive_status`-Verzeichnisse enthalten 0 `.ready`-Dateien.
Historische `failed_count`-Werte sind kumulativ: letzter Fehler spätestens
am 28.12., jüngster Archivierungserfolg überall am 01.01. Die direkt mit
`du` gemessenen WAL-Verzeichnisse belegen rund 0,55–0,61 GiB, trotz aktuell
0 B Slot-Rückstand. Kein aktueller Slot-/Archivierungsstau und kein daraus
begründeter weiterer Manifestfix.

Die direkten SQL-Rohdaten und die Zusammenfassung liegen privat unter
`/tmp/keller-inspection-20270101/direct-sql/`; keine Datenbank-Nutzdaten
wurden abgefragt oder versioniert.

## Grenzen und nächste Schritte

Kein Restore, unabhängiger vollständiger S3-Abgleich oder Zustellungstest an
einzelne Empfänger wurde durchgeführt. Externe Ceph-/Proxmox-Systeme sind
getrennt vom Kubernetes-Gesundheitsstatus zu bewerten.
