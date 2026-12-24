# KellerIO-Clusterinspektion vom 23.12.2026

Die lesende Momentaufnahme des Keller-main-Clusters entstand am 23.12.2026
zwischen etwa 21:03 und 21:12 UTC. Die Inspektion ist **unvollständig**; sie
belegt weder einen Zustand „alles gesund“ noch einen konkreten Manifest-Fix.
Es wurden keine Clusterressourcen geändert und keine zusätzlichen Zugangsdaten
verwendet.

## Bestätigter Zustand

- Alle acht Nodes waren `Ready`; `NetworkUnavailable`, `MemoryPressure`,
  `DiskPressure` und `PIDPressure` waren jeweils `False`. Kubernetes meldete
  v1.36.0. Sieben Nodes liefen mit Talos v1.14.4, `kellerio-cp3` mit v1.14.8.
- Alle 49 ArgoCD-Applications meldeten `Synced` und `Healthy`. Das ist der
  Controllerstatus, kein unabhängiger Render- oder Funktionstest. Die meisten
  Anwendungen meldeten den aktuellen `main`-Stand `91cfad77920a4a1b8ae429b69444f4faf6663b17`;
  extern bezogene Anwendungen haben eigene Revisionen.
- 70 Deployments, 16 StatefulSets und acht DaemonSets meldeten ihre gewünschte
  Anzahl Replikate bereit. Von 262 Pods waren 178 `Running` und Ready; 83 waren
  `Completed`. Ein `Error`-Pod war der alte `bankabgleich`-Pod vom 17.12. und
  nicht Teil einer aktuellen laufenden Replikatgruppe.
- Alle 22 CNPG-Instanz-Pods aus 11 Clustern waren Ready. Die fünf MariaDB-
  Datenbank-StatefulSet-Pods waren ebenfalls Ready; drei Operator-Pods sind
  darin nicht mitgezählt. Pod-Readiness belegt keine Replikationsgesundheit.
- Die jüngste hier erfasste laufende Pod-Neustartzeit war `ruphish` PostgreSQL
  Instanz 1 am 21.12. um 14:52:14 UTC; der vorherige Container endete mit Exit 0.
  Damit lag der Neustart zum Snapshot mehr als 48 Stunden zurück. Beim
  Ingress-Pod lagen die erfassten Neustarts etwa 2 Tage und 5 Stunden zurück.
- 60 von 60 PVCs waren `Bound`. Die PV-Namen waren eindeutig; daraus werden
  keine StorageClass/Provisioner, Volume-Quellen, getrennten Backends oder
  unterschiedlichen physischen Handles abgeleitet.
- `ruphish-pg` meldete zwei bereite Instanzen und Primary `pg-2`. Der tägliche
  ScheduledBackup um 02:40 UTC war am Prüftag um 02:42:01 UTC abgeschlossen;
  die erfassten Termine vom 08. bis 23.12. waren erfolgreich. Im begrenzten
  Primary-Logausschnitt war um 21:08:07 UTC ein erfolgreicher WAL-Archivversuch
  zu sehen. Das ist kein unabhängiger S3- oder Restore-Nachweis.
- Die 13 täglichen Datei-/Offsite-Backup-Podfamilien meldeten für den 23.12.
  jeweils `Succeeded` und Exit 0. Die erfassten Abschlusszeiten lagen zwischen
  02:17:03 UTC (Paperless) und 05:10:02 UTC (Kimai), etwa 16 bis 19 Stunden vor
  dem Snapshot. In den letzten 20 Logzeilen gab es bei 12 Familien keine
  Fehler-Schlüsselwörter; Expense wurde bei dieser Logprüfung ausgelassen, um
  Finanzdaten nicht auszuwerten. Die fünf täglichen MariaDB-Backup-Pods
  meldeten ebenfalls `Succeeded`, Exit 0 und keine Fehler-Schlüsselwörter in
  den letzten 20 Logzeilen; Abschlusszeiten 02:00:03–02:30:04 UTC. Das belegt
  weder Datenbank-Backup-CR-/Job-/CronJob-Zustände noch S3-Integrität oder
  Wiederherstellbarkeit und schließt hängende Job-Objekte nicht aus.

## Signale mit begrenzter Aussage

- Im behaltenen Event-Fenster gab es 10 Warnungen unter 119 Events. Sie
  betrafen unter anderem CNPG-Operator, metrics-server sowie mailman,
  roundcube, netbox-valkey, ruphish und wordpress-2. Die betroffenen Pods waren
  zum Snapshot Ready und hatten keine Neustarts innerhalb der letzten 48
  Stunden. Einzelne Probe-Fehler belegen daher keinen anhaltenden Ausfall;
  pauschale Probe-Erhöhungen sind nicht begründet.
- Der gespeicherte `vmalert`-Ausschnitt umfasst 1.000 Zeilen vom 14. bis
  22.12.; darin lagen 21 Timeout-Zeilen innerhalb der letzten 48 Stunden,
  zuletzt zwischen 11:30:55 und 11:32:09 UTC am 22.12. Ursache und aktueller
  Zustand sind nicht belegt.
- Der verfügbare Alertmanager-Logausschnitt endete am 18.12. und zeigte dort
  erfolgreiche Wiederholungsversuche. Aktuelle Zustellung ist damit nicht
  bestätigt. ArgoCD-Benachrichtigungen sind laut gewünschter Konfiguration
  deaktiviert; daraus wird kein Controllerfehler abgeleitet.
- Die öffentliche Metrics-Route löste über DNS `1.1.1.1` auf `192.168.2.246`
  auf; der lokale Resolver `172.16.2.1` gab NODATA. Ein TLS-validierter Request
  mit passendem `--resolve` erreichte den Dienst und erhielt `401 Basic`; es
  wurden keine Authentifizierungsversuche gemacht.

## Vier offene Tiefenprüfungen

Auch Certificate-Reads sowie die CNPG-CRs außerhalb von Ruphish und die
MariaDB-CRs, Jobs und CronJobs waren mit dem vorhandenen Zugang nicht lesbar.
Der Nutzer bestätigte, dass kein weiterer Read-only-Zugang vorhanden ist.

| Prüfung | Stand und Grenze |
| --- | --- |
| Alerts über 48 Stunden | Kein vollständiger Active/Resolved-Verlauf samt Zählern verfügbar. `vmalert`-Timeouts vom 22.12. sind ein begrenzter Logbefund, kein Beleg für einen aktiven Fehler. |
| `du` gegenüber Kubelet-PVC-Statistiken | Keine `exec`-/`du`-Prüfung; Node-Proxy-Statistiken waren verboten. Es gibt keinen Verzeichnis-/Kubelet-Vergleich und keine aktuelle Volume-Auslastung. |
| Alle CNPG-Slots und zurückgehaltenes WAL | 22/22 Instanz-Pods waren Ready; Slot-Zustand und WAL-Rückstand konnten für keine Instanz direkt geprüft werden. Pod-Readiness ist kein Replikationsnachweis. |
| Statische lokale PVs auf gemeinsamem Dateisystem | PV-Listen und GETs waren Forbidden. Eine Suche im aktuellen Worktree nach `^[[:space:]]*kind:[[:space:]]*PersistentVolume[[:space:]]*$` in YAML-Dateien außerhalb von Dokumentation, temporären und Chart-Dateien ergab keine Treffer. Das ist kein Beweis für Abwesenheit live. Der Bericht vom 18.12. beschrieb damalige Live-PVs als Ceph-RBD; diese historische Beobachtung bestätigt den heutigen Zustand nicht. |

## Priorisierte nächste Schritte

1. Bei autorisiert verfügbarem Metrikzugriff die tatsächlichen 21 `vmalert`-
   Timeouts vom 22.12. untersuchen: Abfrage-Laufzeiten mit Ressourcen- und
   Storage-Zustand zeitlich korrelieren. Ursache ist nicht nachgewiesen; keine
   Timeout-Werte blind erhöhen.
2. Die vier Tiefenprüfungen mit bereits autorisierten Read-only-Rechten
   vervollständigen. Es gibt keine aus dieser Inspektion abgeleitete
   Zugangserweiterung.
3. Backup-Aussagen auf den bestätigten Pod-/Logumfang begrenzen. S3-Integrität
   und Restore separat nachweisen; erfolgreiche Backup-Pods ersetzen keinen
   Restore-Test.
4. Erst bei bestätigter konkreter Abweichung einen GitOps-Fix formulieren und
   die gerenderten Manifeste prüfen. Derzeit ist kein solcher Fix belegt.
