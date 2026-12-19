# Paperless-ngx: Upgrade von 2.20.15 auf 3.x

Stand: 13.11.2026. Dieses Runbook trennt den verpflichtenden 2.x-Zwischenstand
bewusst vom Major-Upgrade. ArgoCD darf beide Schritte nicht in einem Sync
ueberspringen.

## Zielversionen

- Letztes stabiles 2.x-Release: `2.20.15` vom 27.04.2026.
- Aktuelles stabiles 3.x-Release und Ziel: `3.4.2` vom 03.11.2026 (geprueft
  13.11.2026). Der direkte Sprung von der nachweislich gelaufenen 2.20.15 auf
  die aktuelle 3.x ist unterstuetzt; Zwischenversionen muessen nicht einzeln
  ausgerollt werden. 3.3.0 bis 3.4.2 nennen keine Breaking Changes, und
  `docs/migration-v3.md` ist in `v3.4.2` zeichengleich mit `v3.3.4`. Seit
  3.3.4 gibt es kein neues Security Advisory.
- 3.4.0 erzeugt PDF-Vorschaubilder mit poppler-utils und entfernt ImageMagick
  aus dem Image; 3.4.1/3.4.2 sind reine Fehlerkorrekturen. Bei der Abnahme
  deshalb die Vorschaubilder neu konsumierter Dokumente pruefen.
- Versionen vor `3.3.2` nicht einsetzen: 3.3.2 schliesst GHSA-c8f3-pqr2-rr24
  (Informationsabfluss bei KI-Klassifizierung besitzerloser Dokumente).
- `3.0.1` nicht einsetzen: dessen Datenbankmigration verhindert den Start;
  `3.0.2` enthaelt die Korrektur.
- Versionen bis einschliesslich `3.1.1` nicht einsetzen: `3.1.2` schliesst die
  Path-Traversal-Luecke GHSA-2jhj-xqrq-rmrq. `3.2.0` ist durch 3.2.1 ersetzt;
  3.2.1 repariert unter anderem die automatische Tantivy-Neuerstellung bei
  fehlenden Indexdateien.
- Das Helm-Chart `gabe565/paperless-ngx` ist bereits auf dem aktuellen Stand
  `0.24.1`. Sein veraltetes `appVersion: 2.14.7` beeinflusst nur Labels;
  `image.tag` steuert das tatsaechliche Image. Ein Chart-Bump ist nicht noetig.

## Planstatus

| Phase | Status | Naechster Schritt |
|---|---|---|
| 0: Offsite-Backup der Dokumente | Abgeschlossen 01.11.: laeuft taeglich seit 28.10., Restore-Test bestanden | Gatus `paperless/offsite-backup` beobachten |
| 1: 2.20.15 | Abgeschlossen | Export und PVC-Snapshots vom 02.08. behalten; das damalige CNPG-Backup ist abgelaufen |
| Stabilisierung | Abgeschlossen 13.11.: Skript bestanden; Upgrade auf Entscheidung von Ingo vorgezogen, der Pod mit 500m CPU / 4Gi lief erst 5 von 7 Tagen (siehe Nachtrag 13.11.) | Vor Phase 2 und vor dem Merge von Phase 3 das Skript erneut laufen lassen |
| 2: 3.x-Recovery-Punkt | Abgeschlossen 13.11.: erzeugt bei gestopptem Paperless (#485), Snapshot- und Postgres-Restore getestet | Artefakte bis nach der Abnahme behalten (Abschnitt Phase-2-Artefakte) |
| 3: 3.x-Change | Abgeschlossen 13.11.: #486 gemergt, 3.4.2 laeuft seit 12:50 UTC | – |
| Abnahme | 13.11. bis auf den Duplikat-Test erledigt (siehe Ergebnis erster 3.x-Start) | Duplikat-Test; Recovery-Artefakte und 90-Tage-Retention erst nach Ingos Verzicht auf den Rollback abbauen |

## Gepruefter Ist-Stand

Am 23.09.2026 wurden Repository, gerendertes Manifest und Cluster read-only
geprueft:

| Bereich | Ergebnis |
|---|---|
| Laufende App | `2.20.15`, Deployment `1/1`; aktueller Pod seit 32 Tagen ohne Container-Restart |
| GitOps | `app-paperless-ngx` ist `Synced` und `Healthy`; PR #89 ist gemergt |
| Datenbank | CNPG/PostgreSQL 17.2, Cluster gesund; PostgreSQL >=14 wird von Paperless 3 unterstuetzt |
| Backup | Taegliche CNPG-Backups laufen; `paperless-pg-20260923020000` ist `completed`. Die Retention ist fuer das 3.x-Recovery-Gate deklarativ auf 90 Tage erhoeht. Die Backups ersetzen kein Backup der Paperless-PVCs oder der externen Scanner-Inbox |
| Broker | Valkey 8.1 ueber `redis://paperless-valkey:6379`, kompatibel |
| Secret | `PAPERLESS_SECRET_KEY` ist im SOPS-Secret vorhanden und muss unveraendert bleiben |
| DB-Konfiguration | `PAPERLESS_DBENGINE=postgresql` ist bereits explizit gesetzt; keine veralteten erweiterten DB-Variablen im Manifest |
| Volumes | `data`, `media` und `export` liegen auf RBD-PVCs; `consume` bindet `//192.168.2.75/scanner` per SMB-CSI ein |
| Rollout | Eine Replica und Strategie `Recreate`; keine parallelen App-Migrationen |
| CPU | Alle Worker haben `pni`, `ssse3`, `sse4_1`, `sse4_2`, `popcnt` und `cx16`; NumPys `x86-64-v2`-Minimum ist erfuellt |
| Chart-Ressourcen | Kein HPA; Redis-Subchart bleibt deaktiviert |
| Verschluesselung | Keine `.gpg`-Dateien im Media-PVC gefunden; keine Passphrase oder Consume-Skripte im Deployment konfiguriert |
| Export-Platz | 1,9 GiB frei; Media-PVC derzeit nur 42 MiB belegt |
| Ressourcen | Messpunkt vom 23.09.2026: 890 MiB von 1536 MiB Container-Limit; Cgroup meldet 229 `memory.max`-Ereignisse, aber keine `oom_kill`-Ereignisse |
| Offener Fehler | 40 Celery-Child-Prozesse meldeten in den letzten sieben Tagen nicht rechtzeitig `WORKER_UP` und wurden danach als per `SIGKILL` beendet protokolliert; der Hauptprozess lief weiter |

### Nachtrag 27.10.2026

Der Bestand ist seit September stark gewachsen; mehrere Annahmen oben gelten
nicht mehr:

| Bereich | Ergebnis |
|---|---|
| Bestand | 398 Dokumente (erstes 01.02.2026), 6 Benutzer, 2 Workflows; DB 24 MB |
| Media-PVC | 688 MiB belegt: Originale 325 MiB, Archiv 353 MiB, Thumbnails 11 MiB |
| Offsite | **Bis Phase 0 keine Offsite-Kopie der Dokumentdateien.** Garage erhaelt nur das CNPG-Backup (Metadaten); die Snapshots vom 02.08. liegen im selben Ceph-Pool und enthalten die neuen Dokumente nicht |
| Ressourcen | Limit 3 Gi seit 26.10.; vorher vier OOMKills am 26.10. (bis 21:00) mit 1536 Mi waehrend eines Massen-Uploads. Working-Set-Spitze laut VictoriaMetrics 2270 MiB; `memory.peak` der Cgroup erreicht 3072 MiB inkl. Seitencache, ohne `max`- oder `oom`-Ereignisse |
| Celery-Timeouts | Aus `celery.log*` auf der data-PVC (Historie ab 04.09.): 116 zwischen 21. und 25.09., einer am 16.10., seitdem keiner |
| Export-PVC | 2 Gi reichen nur knapp fuer einen Export; in Phase 0 auf 5 Gi erweitert |

### Historische Phase-1-Artefakte vom 02.08.2026

Paperless 2.20.6 war fuer alle folgenden Sicherungen auf null Replicas skaliert;
die Scanner-Inbox war leer:

| Artefakt | Wert |
|---|---|
| Paperless-Export | 48 Dokumente; lokales Archiv `/home/ingo/ansible/backups/paperless-pre-2.20.15-20260802.tar.gz`, 45 MiB |
| Export SHA-256 | `590ad83f243baae66f08681a824586de3b426d922381cc23d7d0d68268dc4650` |
| CNPG-Backup | `paperless-pg-pre-22015-20260802`; Barman-ID `20260802T171946`; WAL `000000010000000F00000017`; durch die 30-Tage-Retention seit ca. 01.09.2026 geloescht |
| Data-Snapshot | `paperless-data-pre-22015-20260802`; Content `snapcontent-8fd96659-0375-4e0f-a8a8-f3b01603b9db` |
| Media-Snapshot | `paperless-media-pre-22015-20260802`; Content `snapcontent-81bea0d7-b40f-403b-bded-19fdb3db30c7` |

Export-Manifest und Datenbank enthielten beide exakt 48 Dokumente. Die beiden
`VolumeSnapshot`-Objekte bleiben bis nach der 3.x-Abnahme deklarativ erhalten.
Da das Barman-Backup abgelaufen ist, bilden diese Artefakte heute **keinen
vollstaendigen, punktgenauen Rollback** auf den damaligen Datenbankstand mehr.
Der Export ist ein separat zu testender logischer Datenrettungsweg; die
Snapshots sichern nur die damaligen Dateien.

Vor dem Major-Upgrade trotzdem manuell zu bestaetigen:

- Es gibt auch in extern eingebundenen oder nicht im Deployment sichtbaren
  Pre-/Post-Consume-Skripten keine Positionsparameter `$1` bis `$8`. Falls doch,
  auf die dokumentierten `DOCUMENT_*`-Umgebungsvariablen umstellen.
- Wichtige gespeicherte Suchen, die unqualifiziert Notizen oder Custom Fields
  durchsuchen, sind erfasst.
- Der vollstaendige 2.20.15-Export laeuft erfolgreich durch und wird ausserhalb
  des Cluster-Ceph gesichert.

## Phase 1: 2.20.15 ausrollen (abgeschlossen)

PR [#89](https://github.com/keller-IO/kubernetes-gitops/pull/89) wurde am
02.08.2026 gemergt. Das Image `2.20.15` laeuft produktiv; ArgoCD meldet die App
am 23.09.2026 als `Synced` und `Healthy`. Der aktuelle Pod ist `Ready`, hat keine
Container-Restarts und verarbeitet Mail-, Workflow-, Index- und
Classifier-Aufgaben. Damit ist die von Paperless 3 verlangte 2.20.15-Migration
tatsaechlich ausgefuehrt und nicht nur in Git vorhanden.

Die Snapshots und der Export vom 02.08. bleiben als historische
Wiederherstellungsartefakte erhalten. Das zugehoerige Barman-Backup wurde durch
die 30-Tage-Retention geloescht; ein deterministischer Restore des damaligen
2.20.6-Gesamtstands ist daher nicht mehr moeglich. Sie sind wegen der seitdem
erfolgten produktiven Aenderungen ohnehin **nicht** der Recovery-Punkt fuer das
3.x-Upgrade; Phase 2 erzeugt dafuer neue Artefakte.

Paperless 3 prueft die 2.20.15-Migrationen und verweigert einen direkten Sprung
von 2.20.6.

### Phase-1-Abnahme vom 02.08.2026

- ArgoCD: `Synced`, `Healthy`, Operation `Succeeded` auf Merge-Commit
  `dc3b7e4b370f28e3e5b63e96b58131aafd8db72f`.
- Paperless meldet beim Start `v2.20.15`; keine ausstehenden Migrationen und
  `System check identified no issues`.
- Deployment `1/1`, keine Pod-Restarts; PostgreSQL und Valkey gesund.
- Oeffentliche Login-Seite HTTP 200 und Keycloak-OIDC-Schaltflaeche vorhanden.
- SMB-Polling aktiv. `BRN94DDF86F11BA_000103.pdf` und
  `BRN94DDF86F11BA_000105.pdf` wurden erfolgreich konsumiert; die Inbox ist
  danach leer und die Datenbank enthaelt 50 Dokumente.
- Interaktiven Keycloak-Login, Dokumentanzeige und Suche vor dem 3.x-Preflight
  noch einmal mit einem Benutzerkonto bestaetigen.

## Phase 0: Offsite-Backup der Dokumente

Unabhaengig vom Upgrade und vor allem anderen: Die Dokumente sind nicht
wiederbeschaffbar und lagen bis hierhin nur auf dem Cluster-Ceph.

CronJob `paperless-offsite-backup` (`apps/base/paperless-ngx/offsite-backup.yaml`),
taeglich 03:15:

1. Init-Container `exporter`: `manage.py document_exporter` mit
   `--compare-checksums --delete` inkrementell nach `export/nightly` auf der
   Export-PVC. Laeuft als UID 1000 ohne s6, mit leeren `data`/`consume`
   (lokal mit 2.20.15 und podman getestet). Haelt dabei `media.lock`.
2. Container `rclone`: bricht ab, wenn `manifest.json` fehlt oder leer ist;
   sonst `rclone sync` nach `s3://backup-paperless/export/current/`, geaenderte
   und geloeschte Dateien nach `export/archive/<Zeit>/` (30 Tage),
   `--max-delete 150` gegen Massen-Loeschungen.
3. Ergebnis per Push an Gatus `paperless/offsite-backup` (Heartbeat 26 h). Faellt
   schon der Exporter aus, bleibt der Push aus und der Heartbeat schlaegt an.

Inbetriebnahme:

1. Bucket und Key `backup-paperless` (Quota 20 GiB) nach
   `docs/runbooks/backup-restore.md` anlegen, per curl pruefen und das SOPS-Secret
   `apps/base/paperless-ngx/offsite-backup-s3.sops.yaml` (`paperless-offsite-s3`)
   erzeugen. Der spaetere Umzug des CNPG-Backups in denselben Bucket (`cnpg/`)
   kann diesen Key wiederverwenden.
2. PR mergen; ArgoCD erweitert die Export-PVC online auf 5 Gi.
3. Ersten Lauf nicht bis 03:15 abwarten: Job aus dem CronJob starten
   (mutierend, durch den Menschen):
   `job=paperless-offsite-backup-manuell-$(date +%Y%m%d%H%M)`,
   `kubectl -n paperless-ngx create job --from=cronjob/paperless-offsite-backup "$job"`,
   dann `kubectl -n paperless-ngx wait --for=condition=complete "job/$job" --timeout=70m`.
   Der Zeitstempel im Namen verhindert `AlreadyExists` bei spaeteren Laeufen;
   erst nach `complete` dieses Jobs mit `export/current/` weiterarbeiten.
   `concurrencyPolicy: Forbid` gilt nur fuer geplante Jobs. Zwei Laeufe
   gleichzeitig schreiben beide `export/nightly`, und der Sync des einen
   laedt dann einen halb geschriebenen Export hoch. Vor jedem manuellen Lauf
   deshalb: Kein Job darf aktiv sein
   (`kubectl -n paperless-ngx get jobs -l app.kubernetes.io/component=backup`),
   und der Lauf muss vor dem naechsten 03:15 sicher fertig sein
   (`activeDeadlineSeconds` 1 h). Sonst den CronJob vorher per GitOps
   suspendieren (`spec.suspend: true`).
   Laufzeit, `memory.peak` des Exporters, Objektzahl und Groesse im Bucket
   notieren; die Exporter-Ressourcen danach anhand der Messung festlegen.
4. **Restore-Test** auf einem Wegwerf-LXC auf u22, nicht im Cluster
   (`docs/learnings/restore-klon-ueber-vpn.md`): `export/current/` mit einem
   Key mit Leserecht holen, in eine leere Paperless-2.20.15-Instanz mit eigenem
   Postgres per `document_importer --passphrase` einspielen (Passphrase aus
   `offsite-export-passphrase.sops.yaml`). Dokumentzahl gegen die Produktion
   pruefen, MD5 aller Originale und Archiv-PDFs gegen die Checksummen der
   Produktions-DB (`documents_document.checksum`/`archive_checksum`; Paperless
   speichert MD5) vergleichen, Login und Dokumentanzeige testen. Danach LXC
   loeschen.
5. Erst nach bestandenem Restore-Test gilt Phase 0 als abgeschlossen.

**Ergebnis Restore-Test 01.11.2026: bestanden.** CT 8032 `paperless-restore`
(192.168.23.32) auf u22, Debian 13, 4 Kerne, 4 GB RAM, 30 GB `local-zfs`, Docker;
danach mit `pct destroy 8032 --purge 1` geloescht. Download ueber einen
temporaeren Garage-Key mit reinem Leserecht (`restore-test-paperless`, Schreiben
ergab 403, danach geloescht).

| Pruefung | Ergebnis |
|---|---|
| Quelle | `export/current/` vom Lauf 01.11. 03:15, 2051 Dateien, 1,2 GB, Download 65 s |
| Import | Paperless 2.20.15, leeres Postgres 17, `document_importer --passphrase`: 3722 Objekte, 81 s inklusive Migration und Suchindex |
| Bestand | 683 Dokumente, 7 Benutzer, 22 Tags, 2 Workflows, wie in der Produktion |
| Fehlend | nur #646, das in der Produktion im Papierkorb liegt (siehe unten) |
| Integritaet | MD5 aller 683 Originale und aller Archiv-PDFs gleich den Checksummen der Produktions-DB; DB-Checksummen identisch |
| Sanity-Checker | keine Fehler; drei Dokumente ohne OCR-Text (#42, #48, #62), in der Produktion ebenso |
| HTTP (granian) | Login-Seite 200, API ohne Login 401, mit Login 683 Dokumente, Download des neuesten Originals MD5-gleich, Thumbnail 200, Volltextsuche liefert Treffer |

Der Test lief nur mit Management-Befehlen und dem Webserver, ohne Celery-Worker
und Scheduler: Eine Restore-Instanz darf weder Mail abrufen noch Workflows
ausfuehren. Ablauf als Skript
(`scripts/ops/paperless-restore-test.sh`, Vorbereitung in
`docs/runbooks/backup-restore.md`, Abschnitt Paperless), am selben Tag damit
auf einem frischen LXC wiederholt: gleiches Ergebnis.

Grenze: Dokumente im Papierkorb exportiert `document_exporter` nicht. Sie fehlen
im Offsite-Backup, bis sie wiederhergestellt werden; endgueltig geloeschte
Dokumente sind nur noch im 30-Tage-Archiv `export/archive/` zu finden.

## Stabilitaets-Gate vor 3.x

Der erste 3.x-Start mit Migration und Tantivy-Neuaufbau darf nicht auf eine
instabile Instanz treffen. Pruefung read-only:

```bash
KUBECONFIG=~/ansible/infrastructure/tofu/talos-cluster/envs/kellerIO/kubeconfig \
  scripts/ops/paperless-stabilitaet.sh 7
```

Das Skript wertet die rotierten `celery.log*` auf der data-PVC aus (sie
ueberleben Pod-Wechsel), fragt Restarts, OOMKills und die Working-Set-Spitze der
letzten Tage aus VictoriaMetrics ab und zeigt die Cgroup-Werte seit dem
Container-Start. Bestanden heisst: sieben Tage kein `Timed out waiting for UP
message`, kein Restart, kein OOMKill.

Befund 27.10.2026:

- Die Celery-Timeouts haeuften sich vom 21. bis 25.09. (116) und traten danach nur
  noch einmal auf (16.10., 07:40, waehrend des Mailabrufs). Am 23.09. lag der Pod
  mit 1536 Mi Limit dauerhaft an der Speichergrenze (229 `memory.max`-Ereignisse);
  das passt zu Speicherdruck als Ursache, ist aber nicht bewiesen.
- Die OOMKills vom 26.10. sind mit dem 3-Gi-Limit behoben; der neue Pod laeuft
  seit 27.10. 06:46 ohne Restart und ohne `max`-Ereignisse.
- Das Gate kann daher fruehestens am **03.11.2026** bestehen. Bis dahin taeglich
  das Skript laufen lassen; ein neuer Timeout oder Restart setzt die Frist neu.

Nachtrag 01.11.2026:

- Am 28.10. zwischen 04:00 und 05:00 ein weiterer OOMKill trotz 3 Gi: ein
  Grossformat-Plan ohne Text (103 MP, Force-OCR) brauchte allein ~2,3 GiB. Seit
  225d414 begrenzt `PAPERLESS_OCR_MAX_IMAGE_PIXELS=30000000` die OCR: ab 60 MP
  pro Seite bricht OCRmyPDF ab, der Parser meldet `ParseError` (auch der
  Force-OCR-Fallback nutzt dieselbe Grenze), und der Consume-Task fuer dieses
  Dokument scheitert, statt den Pod zu killen.
- Der Pod laeuft seit 28.10. 15:42 ohne Restart und ohne `max`-/`oom`-Ereignisse,
  `memory.peak` 2716 MiB von 3072 MiB. Keine neuen Celery-Timeouts seit 16.10.
- Neuer fruehester Termin fuer das Gate: **04.11.2026 vormittags**.

Nachtrag 06.11.2026, Gate nicht bestanden:

- Kein Restart, kein OOMKill, kube-state-metrics-Abdeckung 100 %. Aber ein
  Celery-Timeout am 02.11. um 13:00:13: Ein frisch geforkter Worker meldete sich
  nicht rechtzeitig. Folgen hatte das nicht (Celery ersetzte den Prozess, um
  13:01 lief ein Import fehlerfrei). Im Container weder IO- noch Speicherdruck,
  aber CPU-PSI 22 %; `kellerio-wrk1` (4 Kerne) war zu ~80 % ausgelastet, davon
  NetBox ~2 Kerne. Paperless forderte nur 200m CPU an.
- `memory.peak` 3221200896 Byte, also 24 KiB unter dem Limit von 3 GiB, ohne
  `max`-/`oom`-Ereignisse; das 1-min-Raster von VictoriaMetrics zeigt hoechstens
  2676 MiB Working Set. Die Spitze ist kurz und faellt zwischen die Scrapes.
- Massnahme: CPU-Request 500m, Memory-Limit 4Gi (`values.yaml`). Der Rollout
  erzeugt einen neuen Pod; die sieben Tage zaehlen ab dessen Start. Termin fuer
  das Gate: Rollout-Zeitpunkt plus sieben Tage.

Nachtrag 13.11.2026, Upgrade vorgezogen:

- `paperless-stabilitaet.sh 7` um 07:20 UTC: **Gate BESTANDEN**. Kein Restart,
  kein OOMKill, kube-state-metrics-Abdeckung 100 %, letzter Celery-Timeout am
  02.11. (ausserhalb des Fensters ab 06.11.). Working-Set-Spitze 1437 MiB,
  `memory.peak` 1600 MiB von 4096 MiB, keine `max`-/`oom`-Ereignisse.
- Das Skript prueft das Kalenderfenster, nicht die Laufzeit des Pods. Der Pod
  mit 500m CPU / 4Gi laeuft seit 08.11. 07:52 UTC, also fuenf statt der am
  06.11. festgelegten sieben Tage; die Frist waere am 15.11. 07:52 UTC
  abgelaufen. Ingo hat am 13.11. entschieden, das Upgrade auf heute
  vorzuziehen. Die verkuerzte Beobachtung ist damit bewusst akzeptiert; der
  getestete Recovery-Punkt aus Phase 2 bleibt Pflicht.

Weiterhin gilt: Ein laengerer Start-Timeout allein kaschiert Ressourcen- oder
I/O-Stalls und ist kein Stabilitaetsnachweis. Requests/Limits aus Messungen
ableiten, nicht schaetzen.

## Phase 2: Backup- und Preflight-Gate

Vor dem ersten Start von 3.x keine neuen Dokumente konsumieren und keine
Metadaten aendern. Ein leerer Queue-Stand allein ist keine Schreibsperre.

1. Vor Beginn ein Wartungsfenster durchsetzen: schreibende UI-/API-Zugriffe
   sperren, Scanner und andere Produzenten anhalten sowie Mailabruf, Workflows
   und geplante Consumer-Aufgaben pausieren. Danach Celery-/Consume-Warteschlange
   leerlaufen lassen und den weiterhin leeren Zustand kontrollieren.
2. Noch nicht verarbeitete Dateien aus `//192.168.2.75/scanner` separat sichern.
   Die SMB-Inbox ist kein Ceph-PVC und wird von `VolumeSnapshot`s nicht erfasst.
3. Unter laufendem `2.20.15`, aber innerhalb der erzwungenen Schreibsperre,
   einen vollstaendigen Paperless-Export erzeugen: den CronJob
   `paperless-offsite-backup` per GitOps suspendieren, warten, bis kein Job
   mehr aktiv ist, dann einen Job aus dem CronJob starten (Phase 0, Schritt 3),
   danach
   `export/current/` in Garage serverseitig nach `export/pre-3x-<Datum>/` kopieren.
   Dieser Prefix faellt nicht unter die 30-Tage-Bereinigung. Zusaetzlich ein
   Tarball ausserhalb von Garage ablegen und Inhalt sowie SHA-256 pruefen.
   Exporte sind versionsgebunden; dieser Export ist der logische Rueckweg zu
   2.20.15.
4. Den schreibenden Paperless-Pod ueber einen separaten GitOps-Schritt stoppen
   und auf sein Verschwinden sowie das Loesen seiner `VolumeAttachment`s warten.
   Postgres bleibt fuer sein natives Backup aktiv.
5. Die Barman-Retention ist per GitOps auf 90 Tage erhoeht. Vor dem Backup
   bestaetigen, dass dieser Wert live angewendet ist und die gesamte geplante
   Rollbackfrist abdeckt; andernfalls Base-Backup und benoetigte WALs in ein
   separates, nicht von der Retention verwaltetes Ziel kopieren. Die laengere
   Retention erst nach abgeschlossener 3.x-Abnahme oder bewusstem Verzicht auf
   Rollback zuruecknehmen.
6. Ein neues CNPG-Base-Backup inklusive funktionierendem WAL-Archiv erzeugen und
   verifizieren. Danach `VolumeSnapshot`s fuer `data` und `media` erzeugen. Da
   Paperless seit Schritt 4 gestoppt ist, gehoeren Datenbank, PVCs und die
   separate Kopie der Scanner-Inbox zum selben quieszierten Anwendungsstand. Das
   Snapshot-Verfahren steht in `docs/runbooks/backup-restore.md`.
7. Nach Abschluss aller Sicherungen, aber vor dem ersten 3.x-Start, mit
   `pg_create_restore_point` einen eindeutig benannten PostgreSQL-Restore-Punkt
   anlegen und danach mit `pg_switch_wal` den Segmentwechsel erzwingen. Notieren:
   Restore-Punkt, Kubernetes-Backup-Name, `Backup.status.backupId` (Barman-ID),
   Snapshot-Namen sowie Ort, SHA-256 und Zeitstempel der Export- und
   Scanner-Inbox-Sicherung. Bestaetigen, dass das WAL mit dem Restore-Punkt im
   geschuetzten Ziel archiviert wurde. Kubernetes-Name und Barman-ID sind nicht
   austauschbar.
8. Das Rollback-Ziel **vor dem Upgrade echt testen**: auf einem Wegwerf-LXC
   auf u22 (nicht im Cluster, siehe `docs/learnings/restore-klon-ueber-vpn.md`)
   Postgres aus genau dieser Barman-ID mit `targetName` restaurieren und
   Dokument-/Benutzerzahlen pruefen. Aus beiden Snapshots Wegwerf-PVCs erzeugen,
   mounten und exemplarische Dateien lesen; Schreib-/Loeschproben nur auf den
   Restore-PVCs ausfuehren. Namen, Ergebnis und Logs als Abnahmeevidenz
   festhalten. Ohne erfolgreichen Restore-Test kein Major-Upgrade.
9. Die drei oben genannten manuellen Punkte pruefen: externe Consume-Skripte,
   gespeicherte Suchen und den vollstaendigen Export.

### Phase-2-Artefakte vom 13.11.2026

Paperless 2.20.15 lief beim Export und war fuer Backup, Snapshots und
Restore-Punkt auf null Replicas (#485, Pod weg, alle drei `VolumeAttachment`s
geloest, keine Verbindung der Rolle `paperless`).

| Artefakt | Wert |
|---|---|
| Bestand | 727 Dokumente, davon 1 im Papierkorb; 7 Benutzer, 22 Tags, 2 Workflows; `max(modified)` 2026-11-12 05:06:01 UTC, vor dem Export und nach dem Stopp identisch |
| Schreibsperre | Nicht technisch erzwungen (Abweichung von Schritt 1). Stattdessen belegt: Queue 0, Scanner-Inbox auf oberster Ebene leer, keine Mailkonten/-regeln, letzter Login 28.10., Bestand vor Export und nach Stopp gleich |
| Scanner-Inbox | Keine unverarbeiteten Dateien. 381 Dateien liegen im NAS-Papierkorb `@Recycle` (wird nicht konsumiert, nicht gesichert) |
| Export | Job `paperless-offsite-backup-manuell-202611131300`: 726 Dokumente, 0 Originale fehlen |
| Export in Garage | `s3://backup-paperless/export/pre-3x-20261113/`, 2180 Objekte, 1446699434 Byte, `rclone check` gegen `export/current/`: 0 Abweichungen |
| Export lokal | `/home/ingo/ansible/backups/paperless-pre-3x-20261113.tar.gz`, 1318606506 Byte, SHA-256 `2e1913e800ff414b19481744d0ba0fb326d846e4e076097b60aa23b22b034b21`; SHA-256 aller 2180 Dateien gleich dem Stand auf der Export-PVC |
| CNPG-Backup | `paperless-pg-pre-3x-20261113`; Barman-ID `20261113T122116`; 12:21:16 bis 12:21:40 UTC; WAL `00000004000000560000006D` bis `...6E`; von `paperless-pg-1` |
| Restore-Punkt | `pre_3x_20261113`, LSN `56/6F000090`, WAL `00000004000000560000006F`, archiviert 12:22:14 UTC (`pg_stat_archiver`) |
| Data-Snapshot | `paperless-data-pre-3x-20261113`; Content `snapcontent-37b216b0-333c-47cc-afec-f216f222e652`; 12:21:52 UTC |
| Media-Snapshot | `paperless-media-pre-3x-20261113`; Content `snapcontent-c9d7aae2-8cde-4787-8255-3f925f13af5b`; 12:21:52 UTC |
| Snapshot-Restore-Test | Bestanden: Wegwerf-PVCs aus beiden Snapshots gemountet; 727 Originale, 741 Archiv-PDFs, 727 Thumbnails; MD5 aller 1454 in der DB gefuehrten Dateien gleich `checksum`/`archive_checksum`; 14 Archiv-PDFs ohne DB-Eintrag (Altbestand); Schreib-/Loeschprobe nur auf dem Restore-PVC; danach geloescht |
| Postgres-Restore-Test | Bestanden: CT 8032 auf u22 (Docker, CNPG-Image 17.11 per Digest), temporaerer Garage-Key nur mit Leserecht (Schreibversuch 403). `barman-cloud-restore` der Barman-ID `20261113T122116`, `recovery_target_name = 'pre_3x_20261113'`: Log `recovery stopping at restore point "pre_3x_20261113"`, Promotion auf Timeline 5. Dokument-, Benutzer-, Tag-, Workflow- und Migrationszahlen sowie MD5-Digests ueber Checksummen, Inhalte und Benutzer gleich der Produktion. CT und Key danach geloescht |

Die beiden Snapshots stehen deklarativ in
`apps/overlays/main/paperless-ngx/pre-3x-recovery-points.yaml`.

Nur das CNPG-Backup reicht nicht: Dokumente und Such-/Classifier-Daten liegen
auch auf RBD-PVCs. Ein reiner Image-Downgrade nach ausgefuehrten 3.x-Migrationen
ist kein gueltiger Rollback.

## Phase 3: Separater 3.x-Change

In einem neuen PR nach bestandenem Stabilitaets- und Backup-Gate:

1. `image.tag` auf `3.4.2` setzen (Stand 13.11.2026 das aktuelle Release;
   unmittelbar vor dem PR die Releases noch einmal pruefen). Das Image des
   Watchdogs (`watchdog.yaml`) und des Exporters (`offsite-backup.yaml`) im selben
   PR mitziehen; der Exporter muss zur Datenbank-Version passen.
2. Wegen der SMB-Inbox `PAPERLESS_CONSUMER_POLLING` zwingend in
   `PAPERLESS_CONSUMER_POLLING_INTERVAL` umbenennen und den Wert `"10"`
   beibehalten. Der alte Name wird von 3.x nicht mehr ausgewertet.
3. `PAPERLESS_OCR_MODE` von `skip` auf `auto` aendern.
4. `PAPERLESS_ARCHIVE_FILE_GENERATION=always` setzen, um das bisherige Verhalten
   von `skip` beizubehalten: OCR bei vorhandenem Text ueberspringen, aber immer
   eine Archivdatei erzeugen.
5. `PAPERLESS_CONSUMER_DELETE_DUPLICATES="true"` setzen. 3.x erlaubt Duplikate
   standardmaessig; mit dem Wert bleibt das bisherige Ablehnen erhalten, und
   die abgelehnte Datei wird aus dem Scanner-Share geloescht, statt dort den
   Watchdog `paperless_consume-queue` auszuloesen. Der Wert und der Absatz fuer
   `docs/PRODUCTION-READINESS.md` kommen aus dem Draft-PR #415; #415 danach
   ohne Merge schliessen, damit kein zusaetzlicher Pod-Wechsel entsteht.
6. Das Startup-Probe-Budget von derzeit 150 Sekunden fuer den ersten Rollout auf
   mindestens zehn Minuten erhoehen. Beim ersten 3.x-Start wird der inkompatible
   Whoosh-Index automatisch als Tantivy-Index neu aufgebaut. Nach der Abnahme
   anhand der gemessenen Startzeit wieder enger setzen.
7. Den unter dem Stabilitaets-Gate ermittelten Ressourcen-/Worker-Wert
   beibehalten: CPU-Request 500m, Memory-Request 1Gi, Limit 4Gi. Unter 2.20.15
   lag die Spitze seit 08.11. bei 1600 MiB; fuer Migration und
   Index-Neuaufbau ist der Bedarf nicht gemessen, deshalb `memory.peak` und
   `memory.events` waehrend des ersten Starts beobachten.
8. Manifest rendern und kontrollieren: genau eine App-Replica, `Recreate`, kein
   HPA, unveraenderte Storage-Mounts und alle Env-Werte am richtigen Namen.
9. `nix develop -c just validate` ausfuehren und den Change separat mergen.

## Beobachtung und Abnahme

Beim ersten 3.x-Sync:

1. Logs bis zum Abschluss von Datenbankmigration und Suchindex-Neuaufbau
   beobachten. Erhoehte CPU-, RAM- und I/O-Last ist dabei erwartbar.
2. Pod-Restarts, OOMKills, `SIGILL` und Probe-Fehler ausschliessen.
3. Admin- und Keycloak-Login testen. Bei OIDC `invalid_client` im Provider-JSON
   `settings.token_auth_method`, typischerweise `client_secret_basic`, setzen.
4. Bei Login-HTTP-403 die reale `X-Forwarded-For`-Kette pruefen und erst danach
   `PAPERLESS_TRUSTED_PROXIES`, `PAPERLESS_ALLAUTH_TRUSTED_PROXY_COUNT` oder
   `PAPERLESS_ALLAUTH_TRUSTED_CLIENT_IP_HEADER` konfigurieren.
5. Dokumentanzeige, Download, Suche, OCR, Consume und Mail-Regeln testen. Ein
   PDF neu konsumieren und sein Vorschaubild pruefen (seit 3.4.0 poppler statt
   ImageMagick). Ein bereits archiviertes Dokument erneut in den Scanner-Share
   legen: Es darf kein zweites Dokument entstehen, und die Datei muss aus dem
   Share verschwinden.
6. OCR-Konfiguration in der Admin-Oberflaeche pruefen. DB-gespeicherte Werte
   werden migriert, Env-Werte haben jedoch Vorrang.
7. Erwartete Datenwirkung bestaetigen: Die bestehende Task-Historie wird bei der
   Migration geloescht; der Dokumentbestand darf sich nicht aendern.
8. Nach bestandener Abnahme den in Phase 2 suspendierten CronJob
   `paperless-offsite-backup` per GitOps wieder aktivieren (`spec.suspend`
   entfernen); der Exporter laeuft dann mit dem 3.x-Image aus Phase 3. Einen
   Job aus dem CronJob starten (Phase 0, Schritt 3), auf Erfolg pruefen und den
   gruenen Gatus-Heartbeat `paperless/offsite-backup` abwarten.
   `export/pre-3x-<Datum>/` bleibt als Rueckweg zu 2.20.15 erhalten.

### Ergebnis erster 3.x-Start, 13.11.2026

| Pruefung | Ergebnis |
|---|---|
| Start | Pod 12:49:52 UTC, bereit 12:51 UTC; alle Migrationen `OK`, `System check identified no issues`; 0 Restarts |
| Speicher | `memory.peak` 1620 MiB von 4096 MiB, keine `max`-/`oom`-Ereignisse |
| Bestand | 727 Dokumente (1 im Papierkorb), 7 Benutzer, 22 Tags, 2 Workflows wie vor dem Upgrade; MD5-Digest ueber Inhalte und Titel unveraendert |
| Checksummen | Migration `documents.0026` stellt `checksum`/`archive_checksum` von MD5 auf SHA-256 um. `scripts/ops/paperless-restore-test.sh` und die MD5-Vergleiche in diesem Runbook gelten nur fuer 2.x-Exporte |
| Suchindex | Tantivy neu aufgebaut, 726 Dokumente (ohne Papierkorb) |
| Consumer | `Watching /usr/src/paperless/consume using polling (interval: 10.0s)` |
| Task-Historie | geleert (erwartet) |
| HTTP | Login-Seite 200, Keycloak-Schaltflaeche vorhanden |
| Durch Ingo | Keycloak-Login, Scannen und Suche funktionieren |
| Hermes-MCP | `paperless` auf hermes01 gegen 3.4.2: `list_metadata`, `search_documents`, `get_document`, `similar_documents` ohne Fehler, API durchgehend 200; Tag „Privat“ bleibt ausgeblendet |
| Offsite-Export | Job `paperless-offsite-backup-manuell-202611131459` mit Image 3.4.2: 731 Dokumente, 0 Originale fehlen, Sync nach Garage ok. #488 entfernte `suspend` nur; ArgoCD meldete `Synced`, der CronJob blieb aber auf `suspend: true`. Erst #489 mit ausdruecklichem `suspend: false` hat ihn reaktiviert |
| Watchdog | Lauf `paperless-watchdog-29909640` mit Image 3.4.2: beide Pushes erfolgreich |
| Nacharbeit | Startup-Probe auf 5 min, `paperless-restore-test.sh` waehlt MD5 oder SHA-256 nach Laenge der Pruefsumme (unter 3.x noch nicht gelaufen), #415 ohne Merge geschlossen |

### Update auf 3.5.1 und LLM-Index, 05.12.2026

| Pruefung | Ergebnis |
|---|---|
| Vorbedingung | NAS 192.168.2.75 war seit 03.12. aus; ohne NAS haengt ein neuer Pod am SMB-Consume-Mount. Nach Wiedereinschalten `nasnfs` in Halbe und auf u22 aktiviert, Mount auf allen 10 Halbe-Nodes und u22 geprueft, Consume-Mount im alten Pod beschreibbar |
| #554 (3.5.1) | App, Watchdog und Offsite-Export auf 3.5.1; Watchdog-CronJob mit ausdruecklichem `suspend: false` (am 03.12. per `kubectl patch` pausiert). Migrationen `documents.0028`-`0030` `OK`, 822 Dokumente, `memory.peak` 792 MiB, Login 200, keine Fehler im Log |
| ALLOWED_HOSTS | 3.5 erlaubt mit `PAPERLESS_URL` nur `paperless.savar.de` und `localhost`; alle Clients nutzen den Namen, Probes sind TCP |
| Watchdog | manueller Lauf mit 3.5.1: beide Pushes HTTP 200 |
| #494 (LLM-Index) | Pod mit `PAPERLESS_AI_*`; Test-Embedding ueber LiteLLM -> SAIA ok (2560 Dim.). Erstaufbau tagsueber per `rebuild` brach nach 296 von 822 Dokumenten am SAIA-Stundenlimit ab; Rest ueber den naechtlichen Update-Task (02:10). Details ADR 0011 |

## Rollback

Nach dem ersten 3.x-Start nicht nur den Image-Tag zuruecksetzen. Stattdessen:

1. Paperless per GitOps auf null Replicas halten und weitere Writes verhindern.
2. CNPG restauriert nicht in-place: Nach `docs/runbooks/backup-restore.md` einen
   neuen Cluster aus dem dokumentierten Backup erstellen. Unter
   `recoveryTarget` sind sowohl `backupID` mit der notierten Barman-ID als auch
   `targetName` mit dem gemeinsamen PostgreSQL-Restore-Punkt zwingend zu setzen;
   sonst kann CNPG ein spaeteres Backup waehlen, von dem der Restore-Punkt nicht
   erreichbar ist. Paperless per GitOps auf den neuen `-rw`-Service umstellen.
3. Neue PVCs aus den dazugehoerigen Snapshots von `data` und `media` erzeugen
   und die Paperless-Manifeste auf diese Restore-Claims umstellen. Die
   Original-Claims bis zur abgeschlossenen Konsistenzpruefung nicht loeschen.
4. Valkey gestoppt halten und seinen persistenten AOF-Datentraeger durch einen
   leeren Restore-PVC ersetzen. Keine 3.x-Queue-Nachrichten duerfen gegen die
   restaurierte 2.20.15-Datenbank laufen.
5. Image und den vollstaendigen 2.20.15-Konfigurationsstand wiederherstellen:
   `PAPERLESS_CONSUMER_POLLING_INTERVAL` zurueck in
   `PAPERLESS_CONSUMER_POLLING="10"` umbenennen,
   `PAPERLESS_OCR_MODE=skip` setzen, die nur fuer 3.x ergaenzten
   `PAPERLESS_ARCHIVE_FILE_GENERATION`- und gegebenenfalls
   `PAPERLESS_CONSUMER_DELETE_DUPLICATES`-Werte entfernen und das vorherige
   Startup-Probe-Budget wiederherstellen. Denselben `PAPERLESS_SECRET_KEY`
   behalten.
6. Zuerst Postgres, dann leeres Valkey und zuletzt Paperless starten. Erst nach
   Konsistenzpruefung den Dienst wieder freigeben und danach gesicherte,
   unvollstaendig konsumierte Scanner-Dateien kontrolliert in die SMB-Inbox
   zuruecklegen.
7. `offsite-backup.yaml` auf die restaurierte Instanz umstellen, im selben
   GitOps-Change wie die App: Exporter-Image auf 2.20.15, `PAPERLESS_DBHOST`
   auf den neuen `-rw`-Service aus Schritt 2 und den `media`-Claim auf den
   Restore-Claim aus Schritt 3. Sonst exportiert der Job den verlassenen
   3.x-Stand. Erst danach den CronJob `paperless-offsite-backup` per GitOps
   wieder aktivieren
   (`spec.suspend` entfernen). Einen Job aus dem CronJob starten (Phase 0,
   Schritt 3), auf Erfolg pruefen und den gruenen Gatus-Heartbeat
   `paperless/offsite-backup` abwarten. Ohne diesen Schritt bleibt das
   taegliche Offsite-Backup dauerhaft aus.

Ein punktgenauer Rollback des Phase-1-Upgrades auf 2.20.6 ist nicht mehr
moeglich, weil das zugehoerige Barman-Backup abgelaufen ist. Im Notfall den
Export vom 02.08. in einer isolierten, leeren 2.20.6-Instanz testweise
importieren und die beiden Snapshots separat zur Dateirettung mounten. Diese
logische Rekonstruktion nicht als Restore des damaligen Gesamtstands behandeln.

## Quellen

- [Paperless-ngx 2.20.15](https://github.com/paperless-ngx/paperless-ngx/releases/tag/v2.20.15)
- [Offizieller v3-Migrationsleitfaden (3.4.2)](https://github.com/paperless-ngx/paperless-ngx/blob/v3.4.2/docs/migration-v3.md)
- [Paperless-ngx 3.4.2](https://github.com/paperless-ngx/paperless-ngx/releases/tag/v3.4.2)
- [Paperless-ngx 3.4.0](https://github.com/paperless-ngx/paperless-ngx/releases/tag/v3.4.0)
- [Paperless-ngx 3.2.1](https://github.com/paperless-ngx/paperless-ngx/releases/tag/v3.2.1)
- [Security Advisory GHSA-c8f3-pqr2-rr24 (behoben in 3.3.2)](https://github.com/paperless-ngx/paperless-ngx/security/advisories/GHSA-c8f3-pqr2-rr24)
- [Warnung zu 3.0.1](https://github.com/paperless-ngx/paperless-ngx/releases/tag/v3.0.1)
- [Security Advisory GHSA-2jhj-xqrq-rmrq](https://github.com/paperless-ngx/paperless-ngx/security/advisories/GHSA-2jhj-xqrq-rmrq)
- [Paperless Backup und Export (3.4.2)](https://github.com/paperless-ngx/paperless-ngx/blob/v3.4.2/docs/administration.md#backup)
- [Celery 5.5: `worker_proc_alive_timeout`](https://docs.celeryq.dev/en/v5.5.3/userguide/configuration.html#worker-proc-alive-timeout)
- [Helm-Chart 0.24.1](https://github.com/gabe565/charts/blob/main/charts/paperless-ngx/Chart.yaml)
- [CNPG 1.25: Recovery Targets](https://cloudnative-pg.io/docs/1.25/recovery#recovery-targets)
