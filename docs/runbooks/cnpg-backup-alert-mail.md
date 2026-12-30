# CNPG-Backup-Mails an die JIT-Liste

Am 30.12.2026 auf Wunsch von Ingo vorbereitet: anhaltende Backup-Probleme
nur einmal taeglich wiederholen und betroffene Datenbanken je Alarmtyp buendeln.
Aktivierung erfolgt nach CI/Review ueber ArgoCD.

Die Route in `infrastructure/base/monitoring/values.yaml` erfasst ausschliesslich
`CNPGBackupTooOld`, `CNPGBackupTooOldWeekly` und `CNPGLastBackupFailed`.
Sie erbt den Empfaenger `jit-mailing-list`, gruppiert nach `alertname` statt
zusaetzlich nach Namespace/Service/Job und verwendet:

- `group_wait: 5m`: erste Meldung nach fuenf Minuten Sammelzeit.
- `group_interval: 30m`: neu betroffene oder erholte Datenbanken innerhalb einer
  bereits gemeldeten Gruppe werden beim naechsten Gruppenlauf gemeldet.
- `repeat_interval: 24h`: unveraenderte aktive Gruppen einmal taeglich erinnern.

Das ist kein fester Tagesdigest: Zustandswechsel koennen zusaetzliche Mails
ausloesen. Die drei Alarmtypen bleiben getrennte Gruppen. Entwarnungen bleiben
aktiv; die Beschreibung jeder Einzelmeldung nennt Namespace und Cluster auch
bei mehreren Datenbanken in einer Mail. Jede Einzelmeldung nennt ihren Status
(`FIRING` oder `RESOLVED`), damit Teilentwarnungen erkennbar bleiben, solange
die Gruppe insgesamt noch aktiv ist. Andere Systemalarme behalten ihre
Gruppierung und Wiederholung nach 12 Stunden. Keine Backup-Schwelle wird erhoeht.

## Anlass und Pruefung

Die zitierte Paperless-Meldung (Backup rund 2,5 Tage alt) gehoerte zum echten
[CNPG-Backup-Stau vom 28.12.](../learnings/cnpg-wal-archive-backup-queue-deadlock.md),
der am 29.12. behoben wurde. Lesende Nachkontrolle am 30.12. ueber
`hermes-readonly/hermes` bestaetigte den neuen taeglichen Lauf
`paperless-pg-20261230020000` als `completed`, Ende `2026-12-30T02:00:43Z`;
Cluster `Ready` und `ContinuousArchiving` waren `True`. Das ersetzt keinen Restore-Test.

Vor Merge die gerenderte Alertmanager-Konfiguration mit `amtool check-config`
pruefen und per `amtool config routes test` bestaetigen, dass alle drei
Backup-Alarme weiterhin `jit-mailing-list` erreichen, Watchdog/InfoInhibitor
weiterhin `null` und andere Warnungen weiterhin die Standardroute verwenden.
Zusaetzlich `nix develop --command just validate` ausfuehren.
Am 30.12. bestanden: `amtool check-config`, acht Routing-Faelle sowie
Assertions fuer Sammelzeiten, 24h-Wiederholung, unveraenderte Standardroute
und aktivierte Entwarnungen am gerenderten Helm-Secret (Chart 0.99.1).
Review-Nachpruefung: `amtool template render` mit einer aktiven und einer
behobenen Datenbank in derselben Gruppe bestaetigt beide Einzelstatus.
Nach ArgoCD-Sync natuerliche Meldungen beobachten; ein Testversand wurde nicht
ausgeloest. Durch Entfernen der speziellen Route gilt wieder die bisherige
Gruppierung mit Wiederholung alle 12 Stunden.

Referenz: [Alertmanager-Routing und Zeitintervalle](https://prometheus.io/docs/alerting/latest/configuration/).
