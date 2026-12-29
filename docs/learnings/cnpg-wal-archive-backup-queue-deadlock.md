# CNPG-Backup-Queue bleibt nach WAL-Archivfehler blockiert

Am 28.12.2026 fielen sieben CNPG-Backups nach Garage-Verbindungstimeouts in
`walArchivingFailing`. Obwohl die WAL-Archivierung am Folgetag wieder lief,
blieben diese Backup-CRs ohne `backupId` und ohne abgeschlossene Reconciliation
in derselben Phase. Die täglichen `ScheduledBackup`-Ressourcen erzeugten
keinen neuen Lauf. `LastBackupSucceeded=True` war kein ausreichender
Frischeindikator: es bezog sich weiter auf den älteren Erfolg.

Das Muster passt zum Upstream-Fehler
[CNPG #10385](https://github.com/cloudnative-pg/cloudnative-pg/issues/10385);
der Fix ist in [PR #12141](https://github.com/cloudnative-pg/cloudnative-pg/pull/12141)
noch offen. Der Cluster lief mit Operator 1.30.2. Die unmittelbare Ursache der
Garage-/Netzwerk-Timeouts vom 28.12. wurde nicht nachgewiesen.

## Recovery

Unter der benannten Incident-Freigabe `CNPG-Backupstau-2026-12-28` wurden
am 29.12. ausschließlich sieben Backup-CR-Statusfelder geändert. Frische
Metriken bestätigten zuvor leere WAL-Archivwarteschlangen aller 22 Instanzen.
Vor jedem Patch wurden Clusterbereitschaft, `ContinuousArchiving`, Backup-UID,
resourceVersion und Phase neu geprüft. Atomare JSON-Patches testeten
UID/resourceVersion/`walArchivingFailing` und setzten nur `status.phase` auf
`failed` sowie Fehlertext und `reconciliationTerminatedAt`. Kein Datenbank-,
PVC- oder S3-Inhalt wurde gelöscht. Die automatischen Folgesicherungen
schreiben regulär nach S3.

Alle sieben ScheduledBackup-Folgeläufe wurden automatisch erstellt und
erfolgreich abgeschlossen. Direkte SQL-Nachkontrollen bestätigten für die
jüngsten abgeschlossenen Backups aller elf Cluster dieselbe Timeline und
archivierte End-WAL-Segmente; die Mailman-Nachkontrolle um 21:46:51 UTC
erfasste bereits den neuen Folgelauf. Um 21:48:59 UTC war nur noch Watchdog
aktiv; alle sieben Backup-Altersalarme waren aufgelöst. Ein separater Restore-Nachweis bleibt
offen. Die Statusänderung beendet
nur die festgefahrenen Versuche und behebt den Operatorfehler nicht.

## Vorbeugung

- Backup-Frische über konkrete Backup-CRs, Alter, `phase`, `backupId` und
  `endWal` prüfen. `LastBackupSucceeded` allein ist kein ausreichender
  Recovery-Nachweis.
- Bei einer festgefahrenen Phase erst aktuelle WAL-Archivierung und
  Clusterbereitschaft nachweisen. Nur den konkret betroffenen CR-Status unter
  expliziter Incident-Freigabe atomar ändern; bei abweichender UID,
  resourceVersion oder Phase abbrechen.
- Den Upstream-Fix nach Release mit gerendertem Operator-Manifest und
  kontrollierter Upgrade-Abnahme übernehmen. Kein spekulativer Operator-Bump.
