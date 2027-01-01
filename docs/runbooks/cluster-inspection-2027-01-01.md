# Clusterinspektion 01.01.2027

Lesende Bestandsaufnahme ab 07:10 UTC gegen `main`
`0f1712e61026f54d010cb41532403a5945dda8fb`. Kubernetes-MCP,
verifizierter ServiceAccount `hermes-readonly:hermes` auf hermes01 und
Grafana-Viewer-Datenquellenproxy wurden verwendet. Keine Live-Ressourcen,
Backup-Läufe oder Testbenachrichtigungen wurden ausgelöst.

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

Der Fix ergänzt ausschließlich `cert-manager.io/cluster-issuer:
letsencrypt-prod`, den bestehenden Host unter `spec.tls` und das
Secret `phonebook-tls`. Host, Backend und unterdrückte Access-Logs bleiben
erhalten. Die gerenderten Manifeste und `just validate` sind vor dem Merge zu
prüfen. Nach ArgoCD-Reconciliation sind Certificate Ready, TLS mit gültigem
Hostnamen und der HTTP-Redirect zu kontrollieren. Kein Phonebook-Token und
keine Kontaktdaten werden für diese Abnahme abgefragt. Ein Revert des
Ingress-Diffs ist der Rückfallweg; er stellt den bisherigen TLS-Fehler wieder her.

## Storage, WAL und historische Ausfälle

Alle 60 live gelesenen PVs verwenden Ceph-RBD (`rbd.csi.ceph.com`, RWO,
`ceph-rbd`) mit 60 unterschiedlichen volumeHandles. **Keine lokalen,
hostPath-, NFS- oder anderen statischen PVs auf gemeinsamen Dateisystemen.**
Damit besteht aktuell kein entsprechender lokaler PV-Verzeichnisfall.
Alle sechs aufbewahrten VolumeSnapshots und Contents sind readyToUse;
das ist kein Restore-Nachweis.

55 Claims liefern aktuelle Kubelet-Nutzungsmetriken. Höchste Belegung etwa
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

## Grenzen und nächste Schritte

Kein neuer direkter `du`/`df`-Vergleich: die vorhandenen Read-only-Identitäten
erlauben kein Pod-Exec. Die dafür nötige enge Ausnahme wurde angefragt, aber
nicht vorausgesetzt. Kubelet-Werte sind deshalb **keine unabhängige Messung
der tatsächlichen Verzeichnisbelegung**. Der direkte Abgleich vom 29.12.
ersetzt keine neue Messung.

Die Slotprüfung beruht auf aktuellen Exporterabfragen; deren SQL filtert
temporäre Slots aus und exportiert weder `wal_status` noch `safe_wal_size`.
Diese Felder und temporäre Slots bleiben bis zu freigegebenen SELECT-Abfragen
auf allen 22 Instanzen ungeprüft. Keine fehlende Serie wird als 0 interpretiert.
Kein Restore, unabhängiger vollständiger S3-Abgleich oder Zustellungstest an
einzelne Empfänger wurde durchgeführt. Externe Ceph-/Proxmox-Systeme sind
getrennt vom Kubernetes-Gesundheitsstatus zu bewerten.
