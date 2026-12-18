# KellerIO-Clusterinspektion vom 18.12.2026

Lesende Momentaufnahme am 18.12.2026, erste Kubernetes-Abfrage
gegen 21:20 UTC, vertiefte Datenbank-/Storage-Prüfung anschließend.
Alle Zeiten sind UTC. Der Kubernetes-Controller meldete überwiegend den
Sollstand `329ad8cf239286b40fbac670b08b86bad87dd385`; extern bezogene Apps
haben eigene Revisionen. Es wurden keine Live-Ressourcen geändert, Backups
angestoßen oder Testbenachrichtigungen versendet. Dieser Bericht und sein
Maßnahmenplan sind Dokumentation, keine Reparatur des externen Betriebs.

## Soll/Ist

| Bereich | Befund |
| --- | --- |
| Nodes | 8/8 Ready, keine NetworkUnavailable-, Memory-, Disk- oder PID-Pressure-Bedingung. |
| Argo CD | 49/49 Applications Healthy und Synced; Controllerstatus, keine unabhängige Renderprüfung. |
| Workloads | 70 Deployments, 16 StatefulSets und 8 DaemonSets vollständig bereit; 262 erhaltene Pods: 178 Running und Ready, 83 Completed, 1 Error. Keine Pending-/Unknown-/CrashLoopBackOff-Pods. |
| Neustarts | Acht laufende Pods mit historischen Neustarts; jüngster vor zehn Tagen, keiner innerhalb von 48 Stunden. |
| Node-Dateisystem | Höchste gemessene `/var`-Belegung 76,93 %; diese aggregierte Abfrage ordnet sie keinem Node zu. |
| Zertifikate | 52/52 Ready, frühester Ablauf 14.01.2027, keines innerhalb von 14 Tagen. |
| Monitoring | Nur Watchdog aktiv. Acht Keller-Grafana-Regeln inaktiv, Auswertung jeweils OK. |

## Ausfälle und Alarmierung

**cp2 war am 18.12. etwa 16:19–20:47 nicht erreichbar**, also rund viereinhalb
Stunden. Ein Reboot-Event um 20:47:17 und der Ready-Wechsel um 20:47:26
bestätigen die Rückkehr. Zugehörige Pod-/DaemonSet-Alarme endeten gegen
20:47, vmagent-`TooManyLogs`/`ScrapeErrors` gegen 20:52. Startup-Fehler von
Ingress, Cilium und Scheduler lagen innerhalb von 26 Sekunden nach dem Reboot;
aktuell sind ihre Workloads bereit. Die Ausfall- und Reboot-Ursache ist offen.
Die Alarmhistorie beruht auf im 60-Sekunden-Abstand abgetasteten Metriken
und ersetzt kein vollständiges Ereignisprotokoll. Ein gruppierter Kubelet-TargetDown-Alarm begann bereits
gegen 16:15; dieser allein ordnet den früheren Beginn nicht eindeutig cp2 zu.
`InfoInhibitor` war für Mastodon kurz gegen 03:33–03:37 aktiv.

`bankabgleich-29958120` scheiterte am 17.12. um 06:00 beim Aufbau eines
FinTS-Dialogs; `KubeJobFailed` war etwa 17.12. 06:16–18.12. 06:00 aktiv.
Der folgende tägliche Lauf war erfolgreich. Aktuell besteht daraus kein
Reparaturbedarf; bei Wiederholung Dialoginitialisierung gezielt untersuchen.
Finanzielle Kontoidentifikatoren wurden nicht in diesen Bericht übernommen.

Innerhalb der letzten 48 Stunden wurden 26 E-Mail-Benachrichtigungsversuche
und keine endgültigen Fehler gezählt. SMTP meldete am 18.12. um 16:19:50
vorübergehend `451`; die Wiederholung fünf Sekunden später war erfolgreich.
Das beweist keine Zustellung in einzelne Postfächer. vmalert zählte einen
Auswertungsfehler und keine Remote-Write-Fehler; vmagent zählte keine
verworfenen Samples. Die Metrik für verworfene vmalert-Samples fehlte;
ihren Wert kann diese Prüfung nicht bestimmen.

Außerhalb des Kubernetes-Clusters waren in Grafana folgende Alarme aktiv:
`Outbound bounce spike`, Ceph-Gesundheit ungleich OK, Corosync-Retransmits/
keine aktiven Links sowie ein in Corosync fehlender Proxmox-Node. Diese externen
Alarme sind offen; ihre Ursachen wurden mit dem Kubernetes-Status nicht geklärt.

Ein einzelner Valkey-Readiness-Timeout bei Netbox um 21:18:31 und ein
Ruphish-Readiness-503 um 20:56:18 führten in der aktuellen Pod-Abfrage nicht
zu Unready-Zustand oder Neustarts. Auf Wiederholung achten. Talos steht auf
cp3 bei v1.14.6, auf den übrigen sieben Nodes bei v1.14.4; alle nutzen
Kubernetes v1.36.0. Ein unbeabsichtigter Versionsversatz ist nicht belegt.

## Backups und Speicher

Alle 13 konfigurierten Datei-/Offsite-Backup-Jobfamilien liefen am 18.12.
erfolgreich. Für elf davon waren abgeschlossene tägliche Läufe
vom 16., 17. und 18.12. vorhanden. Die jüngsten Läufe endeten etwa 16–19 Stunden
vor der Prüfung. Die letzten jeweils 35 Logzeilen enthielten Transfer-/Listen-
Zusammenfassungen und keine gefundenen Fehler. Gleiche WordPress-Objektzahlen
sind erwartbar: Beide Jobs listen denselben Bucket, sichern aber unterschiedliche
Präfixe und Quell-PVCs. Expense-Trackers 21 B entsprechen `last-run.txt`; das
Receipt-Verzeichnis enthält derzeit keine Nutzdateien. Ein unabhängiger
S3-Objektabgleich und ein Restore wurden nicht durchgeführt.

Um 21:26 wurden 60/60 PVs und PVCs als Bound gegengeprüft. Alle PVs verwenden
Ceph-RBD mit eindeutigen CSI-Handles; keine lokalen, hostPath- oder NFS-PVs.
Damit gibt es keine statischen lokalen PV-Verzeichnisse auf gemeinsam
genutzten Dateisystemen.
55 Claims lieferten Kubelet-Statistiken, 54 konnten direkt mit `du`/`df`
gemessen werden. 53 Vergleiche lagen innerhalb von 5 MiB; beim aktiven
VMSingle betrug die Differenz 9,94 MiB (etwa 0,1 %), vereinbar mit versetzten
Messzeitpunkten. Die höchste Belegung lag bei VMSingle mit 45,8 %, gefolgt von
Mastodon PostgreSQL (36,7 %) und Paperless-Export (36,4 %). Die höchste
Inode-Belegung betrug 4,14 % bei Matomo.

Ohne direkte Verzeichnismessung blieben `goloom/goloom-data` (kein Shell-
Werkzeug im Image), `jitmgmt/jitmgmt-fints` (Job abgeschlossen) sowie die vier
nicht gemounteten Claims `authentik/data-authentik-valkey-0`,
`kite/kite-storage`, `wordpress-3/data-wordpress-mariadb-0` und
`wordpress-3/wordpress`. Die Aufbewahrungsentscheidung für die im Vortagsbericht
identifizierten Altbestände bleibt offen; es wurde nichts gelöscht.

Alle 22 CNPG-Instanzen wurden mit `default_transaction_read_only=on` und
`SELECT` geprüft. Jede der elf Primaries hatte genau einen aktiven physischen
Slot im Zustand `reserved` und einen streamenden Standby; logische/temporäre
Slots gab es nicht. Standbys hatten keine Slots. Zehn Primaries hielten 0 B
WAL zurück, Goloom 360 B. Primary und Standby waren jeweils auf derselben
Timeline. Größter nicht-NULL Replay-Lag war 0,608 s bei Ruphish; NULL-Werte
wurden nicht als null Sekunden interpretiert. Auf allen elf Primaries gab es
keine `.ready`-Dateien im WAL-Archivstatus. Bei allen elf jüngsten Backups lag
`endWal` auf derselben Timeline und nicht hinter `last_archived_wal`.
Alle elf CNPG-Cluster waren gesund mit jeweils 2/2 Instanzen; die zehn
täglichen Backups vom 18.12. waren abgeschlossen, Mastodons Wochenbackup
vom 13.12. war planmäßig aktuell (nächster Lauf 20.12.). Alle fünf täglichen
MariaDB-Backups waren am 18.12. abgeschlossen. 91 Jobs: 90 Complete, ein
historischer Bankabgleich-Fehler, keiner aktiv. Alle 31 CronJobs hatten
zeitlich passende Erfolge oder erwartete Pausen/Wochentermine.
Alle fünf MariaDBs meldeten `mysql_up=1`; alle Datenbank-Pods waren Ready ohne
Neustarts. Das belegt den aktuellen Betrieb, keine Wiederherstellbarkeit.

## Externes Ceph

`HEALTH_ERR` besteht fort. Alle neun OSDs waren up/in, drei Monitore im Quorum,
MDS 1/1 plus Standby und drei RGWs vorhanden. Gegenüber den 497 sauberen PGs
vom Vortag ist die aktuelle Degradation neu: zuerst 495/497, kurz darauf
496/497 `active+clean`. Die vmimages-PG `9.15` erholte sich; die Kubernetes-PG
`13.d` blieb `active+undersized+degraded+remapped+backfilling`, mit
`up=[5,0,6]`, `acting=[0,6]`. Noch 1.081 Objekte (0,007 %) waren degradiert;
Recovery lief mit 3,4–5,5 MiB/s. Die Abschlussprobe um **21:29:19 UTC**
bestätigte die Erholung: **497/497 PGs `active+clean`**, keine degradierten
Objekte und kein Backfill mehr. Der vorübergehende Redundanzverlust ist
aufgelöst; gesunde Pods allein hätten ihn nicht ausgeschlossen.

OSD 5 zeigte in zwei Messungen 431 beziehungsweise 485 ms Commit-/Apply-
Latenz; die anderen OSDs lagen dabei bei 1–8 ms (Vortag: maximal 5 ms).
In der Abschlussprobe hatte OSD 1 noch 248 ms, OSD 5 111 ms und OSD 8 20 ms;
die Latenzen bleiben somit wechselnd erhöht, obwohl die PGs wieder sauber sind.
Neu ist
außerdem eine BlueFS-DB-Stalled-Read-Warnung für OSD 1; dessen niedrige aktuelle
Latenz widerlegt den Stall nicht. Historische BlueStore-Slow-Ops für OSD
0/1/6/8/10 bestehen fort. Rohbelegung: 74,52 %, 3,5 TiB frei. OSD 1 liegt bei
81,69 % mit 175 GiB frei, weiterhin nahe der 85-%-Nearfull-Schwelle.

`noout`, unsichere CephX-Schlüssel/Tickets, 4 GiB MDS-Cache bei 2 GiB Zielgröße
und 2.035 Strays bestehen fort. OSD 0/1/8/9 und `mds.cloud67` verwenden noch
19.2.6, die übrigen Daemons 19.2.7. Eine Ursache der neuen Degradation oder ein
Zusammenhang mit dem cp2-Ausfall ist nicht nachgewiesen.

## Priorisierter Betriebsplan

1. **Ceph-Latenzen und Redundanzstabilität zuerst bearbeiten.** Der externe
   Storage-Betrieb soll die abgeschlossene Recovery und den stabilen Zustand
   von PG `13.d` nachverfolgen, OSD 5 samt Gerät/Host und OSD 1 samt
   BlueFS-DB-Logs untersuchen. Kapazitätsreserve und Zweck von `noout` klären;
   keine Flags blind entfernen. Abnahme: 497/497 PGs `active+clean`, keine
   wiederkehrenden Stalls, stabile I/O-Latenzen und ausreichender Headroom.
   CephX-Migration, verbleibende Patchstände und MDS-Cache/Strays getrennt mit
   Kompatibilitätsprüfung und Rückfallweg abarbeiten.
2. **cp2-Ausfall und externe Clusterkommunikation klären.** Verantwortliche für
   Talos/Proxmox/Netzwerk sollen Reboot-, Host-, Corosync- und Netzwerkprotokolle
   für 16:00–21:00 sichern und korrelieren. Prüfen, ob der fehlende
   Corosync-Node und die unterbrochenen Links denselben Zeitraum betreffen;
   ein Zusammenhang ist bisher nicht belegt. Abnahme: Ursache oder belastbarer
   Eingrenzungsstand dokumentiert, erwartete Cluster-Mitglieder/Links vorhanden,
   keine erneuten Ausfälle über 24 Stunden.
3. **Mailbetrieb prüfen.** Für `Outbound bounce spike` Queue, Rückläufergründe
   und betroffene Versandwege im externen Mailbetrieb untersuchen. Der
   erfolgreich wiederholte Alertmanager-Versand widerlegt diesen separaten
   Alarm nicht. Abnahme: Ursache behandelt und Bounce-Rate wieder im erwarteten
   Bereich; Benachrichtigungszustellung unabhängig bestätigt.
4. **Wiederherstellbarkeit absichern.** Einen isolierten Restore mit Abgleich
   erwarteter Dateien und Datenbankdaten planen. Die Prüfung hat keinen
   Backup-Pfadfehler ergeben; erfolgreiche Jobs ersetzen keinen Restore.

Aus der aktuellen Kubernetes-Momentaufnahme folgt kein nachgewiesener
Manifestfehler. Daher werden keine spekulativen Ressourcen-, Probe-, Timeout-
oder Storage-Änderungen vorgeschlagen. Live-Reparaturen externer Systeme sind
von der hier autorisierten lesenden Prüfung nicht umfasst.

## Grenzen

Die Event-Abfrage enthielt 224 erhaltene Einträge, darunter sieben Warnings,
und deckt keine lückenlose 48-Stunden-Historie ab. Logstichproben waren begrenzt.
ArgoCD-Gesundheit belegt weder Ende-zu-Ende-Funktion noch Backup-Restaurierbarkeit.
Es gab keinen Restore, vollständigen unabhängigen S3-Abgleich oder E-Mail-Test.
Rohlogs mit Finanzdaten bleiben außerhalb des Repositorys.
