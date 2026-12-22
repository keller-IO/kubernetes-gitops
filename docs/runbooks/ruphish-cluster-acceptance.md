# Ruphish: interne Cluster-Abnahme

Stand: 08.12.2026. Nur interner Betrieb, synthetische Daten, Mailer deaktiviert.
Keine Freigabe für echte Empfänger, SMTP oder öffentliche Landingpages.

## Read-only-Nachweise vor dem RBAC-Fix

Geprüft mit `keller-kubernetes` und einem internen HTTPS-GET:

| Prüfung | Ergebnis |
|---|---|
| ArgoCD `argocd/app-ruphish` | Synced/Healthy; verglichene Revision `5d1ebeda34827ac13ea95a783c46256fdd2f1dad` |
| App und CNPG-Pods | 3/3 bereit, Primary `ruphish-pg-1`, Standby `ruphish-pg-2`, verschiedene Nodes |
| App-Neustarts | Vier beim Erststart am 07.12.; vorheriger Exit 15:21:25Z mit Fehler beim Öffnen/Upgrade der DB; Primary startete PostgreSQL um 15:21:40Z, App läuft seit 15:22:12Z |
| Readiness | Event vom 08.12. 05:06:03Z: HTTP 503; Ursache noch ungeklärt, kein Beleg für defekte Probe |
| HTTPS `/health/ready` | 08.12. 05:35Z: 200, `cache-control: no-store`, HSTS `max-age=31536000; preload`; reguläre Zertifikatsprüfung aktiv |
| WAL-Archivierung | Primary-Log bis 05:31Z: erfolgreiche Archivierung nach `s3://backup-ruphish/cnpg/` |
| Service/App-Konfiguration | ClusterIP 3333, kein Phish-Service, `--disable-mailer`, Phish auf Loopback, Image per Digest, DB-TLS `verify_identity` |
| Ressourcen | App etwa 2m/35Mi, Primary 13m/130Mi, Standby 13m/174Mi; Momentaufnahme, keine Grundlage für ein Downsizing |

Die älteren internen/externalen Zugriffstests im
[Rolloutplan](../superpowers/plans/2026-12-07-ruphish-cluster-rollout.md)
bleiben historische Nachweise; externes 403 wurde hier nicht neu geprüft.

## Diagnoseberechtigungen und Rollout

Vor dem Fix antwortet MCP für CNPG-Cluster/Backups, CiliumNetworkPolicy und
EndpointSlice mit `Forbidden`. `Synced/Healthy` beweist deshalb weder
Backup-Wiederherstellbarkeit noch Policy-Wirkung.

Die App verwaltet Role/RoleBinding `ruphish-mcp-reader` ausschließlich in
`ruphish`. Subject ist `kubernetes-mcp/kubernetes-mcp-sa`; erlaubt sind nur
`get/list/watch` auf CNPG-Cluster, Backups, ScheduledBackups,
CiliumNetworkPolicies und EndpointSlices. Clusterweite MCP-Rechte bleiben
unverändert, Secrets und Schreibzugriff bleiben ausgeschlossen.

1. PR mit bestandenem `nix develop --command just validate`, CI und Review
   mergen. ArgoCD `app-ruphish` synchronisiert automatisch; kein manueller Apply.
2. Per MCP `app-ruphish` auf Synced/Healthy an der Merge-Revision prüfen.
3. Explizit Namespace `ruphish` bei allen folgenden MCP-Aufrufen setzen:
   - `postgresql.cnpg.io/v1 Cluster/ruphish-pg`: Ready-Instanzen,
     `ContinuousArchiving`, `LastBackupSucceeded`, Recovery Point.
   - `postgresql.cnpg.io/v1 ScheduledBackup/ruphish-pg`: täglich,
     `target: primary`, nicht suspendiert.
   - `postgresql.cnpg.io/v1 Backup`: jüngstes Backup `completed`; dessen
     `endWal` muss bereits archiviert sein. Falls `last_archived_wal` nicht
     read-only verfügbar ist, nur mit konkretem Archive-Log des Endsegments
     bestätigen, sonst ausdrücklich offen lassen.
   - `cilium.io/v2 CiliumNetworkPolicy/ruphish`: App-Selector, Ingress
     ingress-nginx/Host auf 3333, Egress nur kube-dns:53 und DB:5432.
   - `discovery.k8s.io/v1 EndpointSlice`: App-Service zeigt auf bereiten
     App-Pod, RW-Service auf den Primary.
4. Internes HTTPS-GET `/health/ready` erneut prüfen, keine Login-/Kampagnen-
   oder Mutationsschritte automatisieren.
5. Ergebnisse mit Revision/Zeit dokumentieren. Rückbau nur per PR durch
   Entfernen von `mcp-reader.yaml` aus der Kustomization; keine App-/DB-
   Änderung nötig.

## Noch offene Abnahme

- [x] Post-Rollout-MCP-Prüfungen einschließlich Base-Backup/endWal (21.12.,
  s. unten; MCP-RBAC sieht keine ArgoCD-Application-Objekte, Rollout über
  Namespace-Ressourcen nachgewiesen).
- [x] Hubble-Flüsse und Drops beobachten; gerenderte Policy ist kein
  Wirksamkeitsnachweis. DB-Policy bleibt separat nach Beobachtung.
- [ ] Externes 403 und tatsächliche Quell-IP/Allowlist erneut nachweisen.
- [x] Bootstrap-Passwortwechsel sowie synthetische UI/Klick/CSV-/CSRF-Abnahme,
  Öffnungstracking AUS, nur `@example.test`.
- [x] Geplanter Switchover: Pool-Recovery ohne App-Neustart und Datenerhalt
  (21.12., s. unten).
- [ ] Physischer Restore in Wegwerf-LXC auf u22, nicht im Cluster;
  Schema/Login/Klick/CSV prüfen.
- [ ] Readiness-503 bei Wiederholung mit DB/Netzwerk/Node-Zustand korrelieren.
- [ ] Cookie-Härtung separat bewerten: HSTS ersetzt kein `Secure`-Cookie
  beim ersten HTTP-Aufruf ohne zuvor gespeicherte HSTS-Policy.
- [ ] Credential-Rotation nach Ausgabe entschlüsselter Secrets abstimmen
  und nachweisen: Registry-Pull, Garage-Backup, Bootstrap/API-Zugang.
  Bootstrap-Secret-Rotation ersetzt nicht die Prüfung aktiver Zugangsdaten.

## Incident-Zwischenstand 10.12.2026: Credentials

Incident `ruphish-prod-abnahme`, Planpaket bestätigt. Noch kein Rotations-PASS:

- Vergleich der entschlüsselten Auth-Tupel ausschließlich im Prozess:
  Ruphish, Kimai und Roundcube identisch; Expense-Tracker und beide
  jitmgmt-Umgebungen abweichend, deshalb unverändert.
- GitLab-Projekt `jit/container-rebuilds` (55): alter Deploy-Token
  `kellerio-pull` (5). Ersatz jeweils nur `read_registry`:
  `kellerio-ruphish-20261210` (8), `kellerio-kimai-20261210` (9),
  `kellerio-roundcube-20261210` (10). Gepinnte Manifeste jeweils HTTP 200
  und SHA-256 passend, unabhängig vom lokalen Image-Cache.
  Heimische Docker-/Containers-Authdateien fehlen. Externe unbekannte
  Nutzer sind damit nicht ausgeschlossen; vor Widerruf weiter abklären.
- Garage-Key `backup-ruphish-20261210`: ausschließlich RW auf
  `backup-ruphish`, kein Owner. Eigene neue Testmarke PUT/GET 200,
  identischer Inhalt, DELETE 204; LIST auf `backups` 403.
- Dieses PR-Paket ändert nur verschlüsselte Zugangsdaten, keine Image-Digests,
  Pods oder Backup-Zeitpläne. Nach Merge Argo-Sync und tatsächlichen
  Credential-Wechsel prüfen, CNPG-Cache neu laden, frisches Primary-Backup
  und End-WAL belegen. Erst dann alte Credentials widerrufen/negativ testen.
- Passwort/API sind noch nicht rotiert. Ein Backup für den S3-Cutover ist
  **kein** endgültiger Restore-Nachweis: nach aktiven Rotationen und deren
  Restart-Negativtests ein weiteres Backup erstellen.

### CNPG 1.30.2: S3-Credential-Reload

Ein Secret-Update allein ist kein verlässlicher Refresh des Barman-Caches:
`UsesSecret` umfasst in dieser Version nicht die S3-Credential-Selektoren.
Nach angewandtem Secret den dokumentierten `cnpg reload` für
`ruphish/ruphish-pg` verwenden. Wenn das Plugin fehlt, entspricht dies
einer Aktualisierung der Cluster-Annotation `cnpg.io/reloadedAt` mit aktuellem
Zeitstempel; nur im freigegebenen Incident ausführen, nicht als Dauerwert
ins Git schreiben. Vorher/nachher DB-Pod-Identitäten und Neustarts prüfen.
Keine laufenden Barman-Prozesse damit als umgestellt annehmen.

Gepinnte Quellbelege:
[Cache-Refresh](https://github.com/cloudnative-pg/cloudnative-pg/blob/v1.30.2/internal/management/controller/cache.go#L79-L112),
[Reload-Schnittstelle](https://github.com/cloudnative-pg/cloudnative-pg/blob/v1.30.2/internal/cmd/plugin/reload/reload.go#L35-L52),
[Secret-Zuordnung](https://github.com/cloudnative-pg/cloudnative-pg/blob/v1.30.2/api/v1/cluster_funcs.go#L1169-L1207).

### Live-Nachweise nach PR #571

PR [#571](https://github.com/keller-IO/kubernetes-gitops/pull/571), Merge
`182d6a2346924985846201217838b0e474ce5f06`, CI und unabhängiger Review ohne
Befunde. ArgoCD erreichte diese Revision für alle drei Anwendungen.
Alle vier Live-Secret-Payloads wurden im Prozess gegen Git verglichen:
identisch, keine Ausgabe der Werte.

| UTC 10.12.2026 | Nachweis |
|---|---|
| 18:49:19 | CNPG-Reload über `cnpg.io/reloadedAt`, kein DB-Neustart |
| 18:49:39 | Primary-Backup `ruphish-pg-prod-abnahme-20261210` completed, Barman-ID `20261210T184920` |
| 18:49:47.022 | Dessen End-WAL `000000010000000300000090` im Archive-Erfolgslog bestätigt |
| 18:51:13 | Altem Garage-Key `backup-ruphish` Read/Write/Owner auf dem Bucket entzogen; alter LIST und GET jeweils 403, neuer LIST 200 |
| 18:51:37 | Post-Sperre-Backup `ruphish-pg-prod-abnahme-20261210-post-revoke` completed, Barman-ID `20261210T185123` |
| 18:51:39.542 | Dessen End-WAL `000000010000000300000093` im Archive-Erfolgslog bestätigt |

Primary weiterhin `ruphish-pg-1`, beide DB-Pod-UIDs, Container-IDs und
Restart-Zähler unverändert (0). Keine bestehenden Backup-Objekte gelöscht.
Damit ist der **Garage-Cutover einschließlich Sperrtest nachgewiesen**.
Der alte Key-Datensatz bleibt ohne Bucket-Rechte erhalten.

Registry-Cutover ausgerollt, aber alter Token **noch aktiv**: bekannte
externe Mitnutzer vor dessen Widerruf mit dem Eigentümer klären.
Passwort/API-Rotation, endgültiges Restore-Backup, physischer Restore,
Switchover und Readiness-Abnahme bleiben **offen**. Die beiden hier
genannten Backups liegen vor den aktiven App-Rotationen und dürfen nicht
als deren Restore-Nachweis verwendet werden.

### Readiness-Diagnose: begrenzter Befund 10.12., 18:53Z

App-Pod unverändert, weiterhin vier historische Erststart-Restarts.
Readiness-Event nun 56, zuletzt `2026-12-10T18:49:43Z`.
Kubelet prüft alle 10 s mit 2 s Timeout; der Application-Service hat
unabhängig davon eine interne 1-s-Deadline einschließlich Poolzugriff.
Im Repository kein zweiter konfigurierter wiederkehrender Health-Aufrufer
gefunden; lokale Pilot-Aufrufe sind keine produktiven Monitore.
Manuelle/externe Aufrufer und externe Gatus-Konfiguration bleiben unbewiesen.

Node `kellerio-wrk5` Ready, keine Memory-/Disk-/PID-Pressure gemeldet.
Read-only-SQL um 18:53Z: zehn App-Verbindungen idle/ClientRead, keine
aktive Warteklasse in dieser Momentaufnahme. Dies lag **nicht** im
Fehlerfenster und schließt Pool-/Storage-Probleme nicht aus.
In den untersuchten 24-h-Primary-Logs keine ERROR/FATAL/PANIC-Records;
289 abgeschlossene Checkpoints, längster 22,219 s. Der jüngste Checkpoint
vor dem Fehler endete um 18:49:30.836Z (Dauer 7,607 s), also rund 12 s
vor der letzten Probe-Störung. Eine bloße Checkpoint-Überlappung erklärt
damit nicht alle beobachteten Fehler.

Standby-Logs enthalten 22 WAL-Receiver-Verbindungsfehler (SQLSTATE 08006);
beide Instanzen aktuell bereit. Deren Ursache und Einfluss sind nicht
nachgewiesen; keine Gleichsetzung mit dem App-503.
Die vorhandene boolesche Health-Antwort trennt Semaphore-Overlap,
Storagefehler, Deadline und Lifecycle nicht. Deshalb als nächsten Schritt
den geplanten semantikerhaltenden Diagnose-Patch testen, nicht pauschal
Timeouts erhöhen. Readiness bleibt **OFFEN**, kein Ursachenfix behauptet.

### Fortsetzung 11.12.2026: Live-Baseline und Diagnose-Patch

Auftrag: interne Abnahme fortsetzen; Kunden-Kick-off und Empfängerliste sind
laut Nutzer vorhanden, Kampagne „Urlaubsplanung 2027“ für die folgende Woche
geplant. Dies ist keine Versandfreigabe. Keine Empfänger importiert,
kein Mailer aktiviert, keine produktiven Ressourcen geändert.

Read-only-Prüfung über den eingeschränkt berechtigten MCP-Endpunkt,
11.12.2026 etwa 09:23–09:25Z:

| Prüfung | Ergebnis |
|---|---|
| ArgoCD `app-ruphish` | Synced/Healthy, verglichene Revision `dc4328a6e4746347dabb887725b70874daa68dcf` |
| App / Datenbank | App 1/1, CNPG 2/2 bereit; Primary `ruphish-pg-1`, Standby `ruphish-pg-2` |
| Identität / Neustarts | App-Pod-UID `e53c0a48-c8f0-4881-a43c-515c594685e4`, vier historische Erststart-Restarts, läuft seit 07.12. 15:22:12Z; beide DBs null Restarts |
| Backup | `ruphish-pg-20261211024000`, target primary, completed; Barman-ID `20261211T024001`, 02:40:01–02:40:11Z; End-WAL `0000000100000003000000F3` in diesem Lauf **nicht** gesondert gegen Archive-Log geprüft |
| CNPG-Conditions | Ready, ContinuousArchiving und LastBackupSucceeded True; vier tägliche und zwei Incident-Backups als completed gelistet |
| Readiness | Event-count **65**, first 07.12. 16:43:03Z, last 11.12. 09:02:13Z; gegenüber dem dokumentierten Zähler 56 neun weitere Meldungen, keine Vollerfassung aller Probes |
| HTTPS | Einmaliger GET `/health/ready` um 09:24:03Z: 200, no-store, HSTS; reguläre Zertifikatsprüfung, kein zusätzlicher Poller |
| Exposition | Mailer weiterhin deaktiviert, Phish-Listener nur Loopback laut App-Startlog; Ingress-Allowlist unverändert; externes 403 nicht erneut geprüft |

Die App-Logs enthalten nur Startup/Ready und keine klassifizierten
Probe-Fehler. Die aktuellen Statusdaten beweisen keine Ursache der 503 und
keine Langzeitstabilität. Historische SQL-/Hubble-Befunde wurden nicht
erneut als vollständiger Nachweis gewertet. Restore und Switchover bleiben
offen; das Tagesbackup liegt vor den noch unbestätigten aktiven Rotationen.

Persistente MCP-Belege unter `~/ruphish-evidence/`:
`20261211T092318Z-cluster-readonly`,
`20261211T092403Z-cluster-readonly`,
`20261211T092447Z-cluster-readonly`.
Der erste Versuch `20261211T092200Z-cluster-readonly` ist **kein**
Abnahmenachweis: parallele JSON-RPC-Anfragen mit gleicher ID lieferten
Timeouts und eine falsch zugeordnete Ressource. Danach ausschließlich
sequenziell mit eindeutigen IDs geprüft.

**Lokaler Diagnose-Patch, noch kein deploybares Artefakt:**

- `0004-readiness-diagnostics.patch`, SHA256
  `55d76b7e52b8f30ed8bdd276470e698e95deaf1eb9351d2511d71ee1d9700630`;
  feste Fehlercodes und monotone Dauer, keine Storage-Error-Texte.
  Semaphore, 1-s-Deadline, bool-Wrapper, Lifecycle-/Schema-Schutz und
  HTTP-Status/JSON/no-store bleiben unverändert.
- RED→GREEN-Nachweise und Testlogs:
  `~/ruphish-evidence/20261211-readiness-diagnostics/`.
  Rust-Health 11/11, gesamtes HTTP-Paket 20/20;
  Python-Image-Tests 43/43; `just validate` erfolgreich, 887/887
  gerenderte Ressourcen valide. Dies ist kein vollständiger Sourcebuild
  und kein sauberer globaler Security-Scan.
- Unabhängiger Read-only-Review des lokalen Patches: keine Critical-,
  Important- oder Minor-Befunde; ausdrückliches **Nein zur Deployment-Reife**.
- Frisches Cargo-Security-Gate **FAIL**: acht Advisory-Fehler,
  `lettre` RUSTSEC-2026-0665 bis -0669 und `serde_json`
  RUSTSEC-2026-0649/-0650/-0659. Abhilfe benötigt separat freigegebene
  Dependency-Patches; laut Audit mindestens `lettre` 0.11.26 und
  `serde_json` 1.0.157. Keine Ausnahmen oder Gate-Abschwächung.
- Vollständiger nativer Workspace-Testbuild unvollständig:
  `campaign_storage`-Compiler und `startup_database`-Linker mit SIGKILL
  unter unverändertem 4-GiB-Limit beendet. Kein Suite-PASS.
  Release-/WASM-Build, Runtime-Scan und Browser-Pilot nicht abgeschlossen;
  kein neuer produktiver Digest, keine Veröffentlichung oder Ausrollung.
- Browser-Handoff zur aktiven Passwortänderung abgelaufen; Änderung und
  Negativtest **nicht bestätigt**. API-Rotation und Registry-Alt-Token-
  Widerruf ebenfalls weiterhin offen. Keine Secret-Werte erfasst.

Nächste Gates: Dependency-Abhilfe ausdrücklich abstimmen; alle Build- und
Pilot-Gates bestehen; Diagnose kontrolliert per GitOps ausrollen und
Fehlerpfad beobachten. Aktive Zugänge einschließlich Negativtests rotieren,
danach neues Restore-Backup mit archiviertem End-WAL; physischer Restore,
erst anschließend geplanter Switchover. Keine Ursachen-/Produktionsfreigabe
aus dem lokalen Diagnose-Patch ableiten.

### Registry-Widerruf 13.12.2026

Der Nutzer bestätigte ausdrücklich: ausschließlich Ruphish, Kimai und
Roundcube nutzen den alten gemeinsamen Registry-Token. Im Incident
`ruphish-prod-abnahme` wurde deshalb der bereits ausgerollte Cutover
abgeschlossen, ohne App-/DB-Neustarts oder Manifeständerungen:

- Vorprüfung: alle drei Argo-Anwendungen Synced/Healthy an Revision
  `dc4328a6e4746347dabb887725b70874daa68dcf`; ihre Registry-Secrets Synced.
  Die drei verschlüsselten Quelldateien stimmen zwischen dieser Revision
  und dem lokalen Prüfstand überein.
- Authority-Metadaten: alter Token `kellerio-pull` (5) sowie Ersatz-Tokens
  8/9/10 zunächst aktiv, jeweils ausschließlich `read_registry`.
  Authentifizierungsidentitäten gegen die tatsächlichen Authority-Metadaten
  geprüft, nicht aus einem vermuteten Benutzernamensmuster abgeleitet.
- Vor Widerruf: alte und neue Auth jeweils an allen drei gepinnten
  Manifest-Digests mit HTTP 200 und SHA256-Übereinstimmung geprüft.
  Direkte Registry-GETs, kein lokaler Image-Cache.
- 13.12. etwa 08:14:44–08:14:50Z: Token 5 bei GitLab widerrufen/entfernt.
  Danach neue Token-Anforderungen mit den alten Credentials für **alle
  drei** Repositories HTTP **401**; Token 5 in Authority-Metadaten
  widerrufen oder nicht mehr vorhanden. Bereits vorher ausgegebene
  kurzlebige Registry-Bearer-Tokens wurden damit nicht separat untersucht.
- Nach Widerruf: alle drei neuen Credentials weiterhin Token-/Manifest-
  HTTP 200, jeweiliger Manifest-SHA256 unverändert passend.
  **Registry-Rotation einschließlich Negativtests PASS.**

Secret-freier Report:
`~/ruphish-evidence/20261213T081450115517Z-registry-revoke.json`;
Vorprüfung:
`~/ruphish-evidence/20261213T081428189901Z-registry-verify-only.json`.
Credentials nur im Prozess verarbeitet, keine Ausgabe oder Authdateien.
Ein Rückwechsel auf den widerrufenen Token ist keine Rückfalloption.

Der Nutzer hat außerdem die gezielten Source-Abhängigkeiten
`lettre` 0.11.26, `serde_json` 1.0.157 und die dafür zwingend benötigte
transitive Abhängigkeit `email-encoding` 0.4.4 freigegeben.
Patch `0005-mail-json-security.patch` lokal umgesetzt, Commit `0e2b9c3`:
Lockfile ausschließlich diese drei Versionen/Prüfsummen geändert; 45
Python-Tests, unveränderte Paket-/Dependency-Listen und sauberes
Upstream-Replay geprüft. Unabhängiger Review ohne Befunde.
`just validate` erfolgreich, 887 valide gerenderte Ressourcen.
Die acht bisherigen Advisories fehlen im neuen Audit, das Gate bleibt
jedoch **FAIL** wegen zurückgezogener `serde`, `serde_core` und
`serde_derive` 1.0.229. Kein neuer Rust-/Runtime-/Pilot-PASS.
Der Nutzer hat anschließend auch diese drei Pakete exakt auf 1.0.230
freigegeben; alle drei sind laut crates.io-Index nicht zurückgezogen.
Die Folgemaßnahme ist lokal umgesetzt, Commit `d7d666d`:
`0006-serde-family-1.0.230.patch`, SHA256
`dfd00291213229951c1b1c2ef60b90ab9545dfc67a7b1e16cab2b9a42b066eb5`.
Exakt drei Versionen/Prüfsummen ändern sich; Paket-/Dependency-Listen und
Manifeste bleiben unverändert. Zwei neue Tests RED→GREEN, 47 Image-Tests
bestanden; unabhängiger Review ohne Befunde.

**Frisches Source-Sicherheitsgate nun PASS**: Cargo exit 0,
666 Pakete, Root-npm ein LOW, keine höheren npm-Befunde, UI-npm null.
Alle sechs Patch-Identitäten und tatsächlicher Lockfile-Hash stimmen.
`just validate` erfolgreich, 129 Python-Tests und 887 valide Ressourcen.
Belege:
`~/ruphish-evidence/20261213-serde-family-gates/fresh-audit-summary.json`.
Vollständiger Source-/Image-Build unter unveränderten 4-GiB-/zwei-CPU-
Grenzen gestartet; zu diesem Zwischenstand noch **kein** Artefakt-,
Runtime- oder vollständiger Pilot-PASS. Das Source-Gate ersetzt diese
noch ausstehenden Nachweise nicht.

Der Nutzer bestätigt am 13.12., das aktive Adminpasswort nach der
Offenlegung bereits geändert zu haben. Dies ist eine Nutzerbestätigung,
kein durch den Agenten ausgeführter Login-/Negativtest und keine
API-Rotation. Die Zugangs-Abnahme bleibt bis zu den vollständigen
Positiv-/Negativtests einschließlich Restart offen. Physischer Restore,
Switchover und Readiness-Abnahme bleiben offen; keine Versandfreigabe.

### Aktiver API-Key 13.12.2026

Im freigegebenen Incident `ruphish-prod-abnahme` wurde der aktive API-Key
um 15:22:33Z separat rotiert. Ein vorheriger nichtmutierender
`GET /api/settings` mit dem exponierten Bootstrap-API-Key war weiterhin
HTTP 200: die vom Nutzer bestätigte Passwortänderung allein hatte ihn
nicht ungültig gemacht.

- Schnittstelle am gepinnten Source geprüft: `POST /api/reset`,
  leeres URL-encoded Formular mit Bearer-Auth; die geheime Response `data`
  ausschließlich im Prozess verarbeitet.
- Reset HTTP 200; anschließend alter Key an `GET /api/settings`
  HTTP **401**, neuer Key HTTP **200**, erwartete Settings-Struktur.
  Keine Account-/Kampagneninhalte ausgegeben.
- Neuer API-Key und ein unabhängig zufälliges neues Bootstrap-Passwort
  SOPS-verschlüsselt in `apps/base/ruphish/secret.sops.yaml` vorbereitet.
  Nur diese beiden Secret-Felder ändern sich; Metadaten unverändert.
  Das aktive Nutzerpasswort wurde durch das Skript **nicht** geändert.
- Verschlüsselter Ersatz zusätzlich im eigenen Verzeichnis mit Modus 0700:
  `~/ruphish-evidence/20261213T152233137022Z-api-rotation/secret.sops.yaml`.
  Secret-freier Report dort in `report.json`; Konsistenz des Repo-Secrets
  mit dem gesicherten verschlüsselten Ersatz im Prozess geprüft.
  Temporäre Klartext-Recovery-Datei nach verifizierter Verschlüsselung
  entfernt. Keine Secret-Werte in Chat, Argumenten oder Logs.

**Aktive API-Rotation einschließlich unmittelbarer Negativtests PASS.**
Noch **kein vollständiger Credential-PASS**: SOPS-/GitOps-Cutover,
kontrollierter App-Rollout, neuer Login/Passwort-Negativtest durch den
Nutzer und erneute API-Negativtests nach Restart stehen aus.
Das finale Restore-Backup muss nach diesen Schritten entstehen.
Keine bestehenden Backups als abschließenden Restore-Nachweis verwenden.

Unabhängiger Review des verschlüsselten Cutover-Vorschlags ohne Befunde;
Reviewer prüfte keine Klartextwerte. Prozess-only-Konsistenzprüfung
durch den ausführenden Agenten bestanden. Repository-Verifikation
`just build && just test && just secrets-check && just validate` erfolgreich;
vollständiges Log im oben genannten geschützten Evidence-Verzeichnis.
Ein neuer Browser-Handoff für den Login mit dem geänderten Passwort
lief erneut ab; danach weiterhin Login-Seite. Kein neuer Login-PASS
behauptet. Die ursprüngliche Nutzerbestätigung der Passwortänderung bleibt
davon getrennt dokumentiert.

### Vollständiger lokaler Neubau und Pilot 13.12.2026

Nach den sechs genehmigten Patches ist der vollständige lokale
Source-/Runtime-Build bestanden, nicht nur das vorgezogene Source-Gate:

| Prüfung | Ergebnis |
|---|---|
| Nativer Rust-Testlauf | 401 bestanden, null fehlgeschlagen; **74 ignoriert**, nicht als bestanden gezählt (39 MySQL, 33 PostgreSQL, ein exakter Binary-Test, ein Messworkload) |
| UI-Artefakttests | 118 bestanden |
| Frische Source-Audits im Fullbuild | Cargo exit 0; Root-npm **3 LOW**, keine höheren; UI-npm null |
| Ruphish-Runtime | 43 erkannte OS-Pakete, null Vulnerabilities |
| Vollständige PostgreSQL-/Browser-Piloten | Zweimal je **10/10 Fälle und 11/11 Browser-Schritte**, synthetisch, kein Versand |
| Cleanup | Null verbleibende eigene Pilot-Container, -Volumes oder -Netze |
| Repository | `just validate` erfolgreich, 129 Python-Tests und 887 valide Ressourcen |
| Ressourcen | Unverändert 4 GiB und zwei CPUs, keine Serialisierungsabweichung nötig |

Image-ID:
`sha256:93c1895f4e8172e88f7e9585455b60159c6be30882e7fb2bc8cb17c01f94f78e`.
OCI-Manifestdigest:
`sha256:0d4d640ec7af0f905ec676877f1323abfa3059b922af154009315f53df9a6398`.
Alle sechs Patch-Identitäten sind im Artefakt und in beiden Piloten
enthalten. Belege persistent unter
`~/ruphish-evidence/20261213-serde-family-gates/verification-final.json`.
Der koordinierende Agent hat `check_reports.py` gegen das Artefakt
erneut erfolgreich ausgeführt, `archive.sha256` geprüft und den
OCI-Manifestdigest mit `skopeo inspect` identisch neu berechnet.

Abgrenzung: Das nicht ausgelieferte Browser-Testimage hat 41 HIGH-
Scanbefunde (13 OS, 28 Sprachpakete), zusätzlich niedrigere Befunde;
sein npm-Gate besteht. Dessen Runtime-Scan wird gemäß bestehender
Testwerkzeug-Freigabe nur erfasst, nicht gegatet. Keine neue Ausnahme
oder Gate-Abschwächung; dies betrifft **nicht** das Ruphish-Runtime-Image.

Noch keine Veröffentlichung oder produktive Image-Umstellung. Abschluss-
Review der gesamten lokalen Änderung und der tatsächlichen Gate-Belege
folgt. Die lokale Abnahme beweist weder den produktiven Readiness-
Fehlergrund noch die CNPG-/Garage-Wiederherstellung oder den Switchover.
Die separate Rollout-Freigabe und alle offenen Cluster-Gates bleiben
erforderlich; kein Kampagnen-PASS.

### Veröffentlichung und PR-Freigabe 13.12.2026

Der finale unabhängige Whole-Branch-/Evidenz-Review hat keine Critical-,
Important- oder Minor-Befunde ergeben. Der Reviewer hat Artefakt-Gates,
Archivprüfsumme, beide tatsächlichen Pilotberichte und Patch-Provenienz
geprüft; lokale Artefakt-Reife bestätigt, Produktionsabnahme ausdrücklich
nicht bestätigt.

Der Nutzer hat **Veröffentlichung und PR-Erstellung** freigegeben,
**nicht Merge oder Rollout**. Das unveränderte OCI-Archiv wurde um
16:23:36–16:23:43Z mit `--preserve-digests` veröffentlicht:

`registry.jit-creatives.de/jit/container-rebuilds/ruphish:git-9a7862819653-diag-0d4d640ec7af@sha256:0d4d640ec7af0f905ec676877f1323abfa3059b922af154009315f53df9a6398`

Tag vorher als nicht vorhanden geprüft; alter Tag nicht überschrieben.
Registry-Digest und SHA256 des tatsächlichen Registry-Manifests
entsprechen beide dem lokal geprüften OCI-Manifestdigest.
Nicht signiert. Temporäre Registry-Authdatei entfernt.
Secret-freier Veröffentlichungsreport:
`~/ruphish-evidence/20261213T162336126972Z-registry-publication/report.json`.

Der PR kombiniert den neuen Image-Digest mit dem vorbereiteten
verschlüsselten Bootstrap-Secret, damit beim späteren kontrollierten
Restart keine alten Bootstrap-Werte mehr geladen werden. Recreate
bedeutet dabei kurze interne Unterbrechung. Mailer bleibt deaktiviert,
DB-/Probe-/Policy-Konfiguration unverändert.
**Merge ist der Rollout**; erst nach CI/Review und Entscheidung des
Nutzers. Danach Benutzer-Login und alte Passwort/API-Credentials negativ
prüfen, Readiness-Gründe beobachten und die übrigen Abnahme-Gates schließen.

Der fertige PR-Stand wurde mit `just validate` erfolgreich geprüft.
Zusätzlich alle GitOps-Quellen mit synthetischen SOPS-Payloads gerendert
und das Ruphish-Overlay kontrolliert: 13 Ressourcen, neuer erwarteter
Digest, eine Recreate-App-Replik mit Mailer aus, unveränderte Probes/
Hardening/Ingress-Allowlist, nur App-ClusterIP 3333, kein HPA, CNPG weiter
zwei Instanzen mit gepinntem Image und Ressourcen.

## Rendern ohne Geheimnisse in Logs

`scripts/render.sh` ruft KSOPS auf und kann mit lokalen Schlüsseln echte
Secrets entschlüsseln. Nicht ungefiltert in Terminal-, Tool- oder CI-Logs
ausgeben. Ein solcher Aufruf hat am 08.12. Secrets in die Toolausgabe
geschrieben; keine Werte in Dokumentation oder PR übernehmen.

Für Validierung `nix develop --command just validate` verwenden: dessen
`scripts/ci/render-all.sh` erzeugt synthetische SOPS-Payloads mit einem
temporären Testschlüssel. Die RBAC-Regressionstests rendern eine temporäre
App-Kopie ohne Secret-Generator. Beides benötigt keine Produktionsschlüssel.

## Fortsetzung 21.12.2026: Funktionstest und Storage-Kontrollmessung

Live ausschließlich über den Read-only-MCP geprüft: ArgoCD Synced/Healthy,
App 1/1 und CNPG 2/2 bereit, keine Pod-Neustarts, Archivierung erfolgreich,
Tagesbackups bis 21.12. completed. Im Event-Zähler wurden 147 Readiness-503
beobachtet; die Prozesslogs klassifizieren wiederholt `storage_timeout`
nach ungefähr 1.000 ms. Der Zähler ist kein Downtime-/Verfügbarkeitsnachweis:
Pod Ready blieb seit 14.12. bestehen. Ein aktueller HTTPS-Readiness-GET
lieferte 200 und HSTS.

### Zusätzlich gefundene persistente Belege

- `~/ruphish-evidence/20261215T151946936638Z-post-restart-api.json`:
  alter API-Zugang 401, neuer 200; Read-only, keine Responsewerte protokolliert.
- `~/ruphish-evidence/20261217-bc3f71e95517-restore-acceptance.json`:
  Restore technisch bestanden, alter Passwortzugang abgewiesen/neuer Login
  erfolgreich durch den Nutzer bestätigt. Dieser menschliche Nachweis wurde
  nicht nachträglich als automatisierter Passworttest ausgegeben.
- `~/ruphish-evidence/20261217-bc3f71e95517-final-restore-report.json`:
  eigene Wiederherstellungsressourcen bereinigt, Backups erhalten.

### Frischer synthetischer Funktions- und CSRF-Test

Über die echte angemeldete UI ausschließlich Gruppe `Abnahme synthetisch`
mit genau `synthetic@example.test` geprüft. Neue Kampagne
`Abnahme-2026-12-21-CSRF` (#2), bestehende Testvorlage und Landingpage
ohne Formular, Öffnungstracking aus. Die Landingpage-Warnung über vom
HTML-Parser korrigierte Struktur wurde anhand der harmlosen Vorschau
`<h1>Synthetischer Test erfolgreich</h1>` geprüft.

- Entwurf speichern/neu laden: PUT 200, Tracking bleibt aus.
- Review bestätigt deaktivierten Mailer, Test-E-Mail-Button deaktiviert;
  Kampagnenstart POST 200, keine Versandversuche.
- Mit ausdrücklicher Incident-Freigabe temporärer Loopback-Port-Forward
  zum Teilnehmerlistener. Abweichender Host-Port 18081 lieferte erwartbar
  zunächst 404; mit dem konfigurierten Host `127.0.0.1:8081` Landingpage 200.
- Neuer Klick: Event #4, Empfänger #2, `2026-12-21T06:02:04Z`, Quelle `public`,
  nicht bearbeitet. UI und API zeigen genau einen Klick; CSV enthält denselben
  Event/Empfänger/Zeitpunkt. Null Öffnungen, Übermittlungen oder Mailannahmen.
- Authentifizierter PUT mit fehlendem bzw. ungültigem CSRF-Token jeweils
  403 `AUTH_CSRF_INVALID`, bevor der ungültige leere Body verarbeitet wird.
  Kein neuer Fremd-Origin-Negativtest durchgeführt.
- Ausschließlich die eigene Testkampagne anschließend abgeschlossen:
  API-Status `Completed`, Empfängerversand `cancelled`, Klickdaten erhalten.
  Vorhandene Kampagne #1 unverändert; keine echten Empfänger importiert.

Beleg:
`~/ruphish-evidence/20261221-ui-click-csv-csrf-acceptance.json`.
Zusätzliche Vorstufenberichte dokumentieren den jeweils damaligen Stand;
der Klick-/CSV-Bericht ist der spätere vollständige Funktionsnachweis.
Alle eigenen Browser-Tabs und Port-Forwards geschlossen.

### Read-only-PostgreSQL-Kontrolle

Der Nutzer hat für `ruphish-prod-abnahme` temporäre Port-Forwards und danach
die Anlage des Diagnosebenutzers ausdrücklich freigegeben. Konto mit
kurzer Passwortgültigkeit, ohne Superuser-/Rollen-/DB-Erstellungs-/Replikations-
oder RLS-Bypass-Rechte, maximal zwei Verbindungen. Nur Schema-USAGE,
SELECT auf die Settings-ID und `pg_read_all_stats`; keine Schreibrechte
auf Anwendungstabellen, keine Schema-CREATE-Rechte. Messungen mit verifiziertem
TLS 1.3 und READ ONLY. Passworteingabe über natives `psql \password`, nicht
als Klartext-SQL oder Prozessargument; lokale Zugangsdaten nur geschützt
außerhalb des Repositories und nach jedem Versuch entfernt.

Das tatsächliche Anwendungsschema heißt `ruphish`, nicht `public`.
Der erste Anlegeversuch wurde deshalb vollständig zurückgerollt.
Danach störte ein Port-Forward-Reset beim Wechsel von DB-Verbindungen die
Diagnose. Eine einzelne durchgehende Verbindung führte sämtliche SELECTs
erfolgreich aus; eine Auswertungsstörung durch mehrzeiliges `json_agg` wurde
zunächst lokal reproduziert und mit vier Parserfällen abgesichert.
Fehlgeschlagene Läufe sind ausdrücklich keine PASS-Belege.

Erfolgreicher Kontrolllauf:

- Acht Settings-SELECTs: 0,886–1,262 ms.
- Acht App-Verbindungen `idle`/`ClientRead` im beobachteten Moment.
- Keine beobachteten Settings-Locks; DB-Zähler deadlocks/conflicts jeweils 0.
- Settings-Primärschlüssel gültig und bereit.
- Alle Diagnosekonten aus allen vier Versuchen nachweislich entfernt,
  lokales Zugangsdatenverzeichnis leer und Port 15432 nicht mehr offen.

Beleg: `~/ruphish-evidence/20261221T061524Z-readonly-db-diagnosis.json`.
Dies misst nicht den SQLx-Pool der App und nicht dessen Netzwerkpfad.
Der Port-Forward meldete auch nach dem erfolgreichen Clientlauf einen Reset;
ein Zusammenhang mit den App-Timeouts ist **nicht** nachgewiesen.

### Nächster Diagnose-Schritt, noch nicht ausgerollt

[Freigegebener Phasenplan](../superpowers/plans/2026-12-21-ruphish-storage-phases.md):
Patch `0007` ergänzt ausschließlich feste Phasen, monotone Dauern und
numerische Pool-Momentaufnahmen. Akquise umfasst weiterhin SQLx-Ping und
Verbindungsaufbau. Kein höherer Timeout und kein zusätzlicher Health-Poller.

Gezielte Health-Tests wurden erst RED, dann GREEN beobachtet; anschließend
225 native Tests in Application/HTTP/Adapters bestanden, 69 ignoriert
ausdrücklich nicht als bestanden gezählt. 51 Ruphish-Python-Tests bestanden,
einschließlich alter Artefaktprovenienz und geordnetem Patch-Stack-Preflight.
Alle sieben Patches wurden erneut auf dem exakten Upstream angewendet;
Health-Dateien und geprüfte Manifeste/Lockfiles entsprechen dem getesteten Stand.

Das bisherige Build-Harness konnte überlappende Folgepatches nicht gemeinsam
anwenden. Jetzt erfolgt die vollständige geordnete Vorprüfung in einer
isolierten Sourcekopie, bevor die echte Buildquelle verändert wird.
Ein Regressionstest weist nach, dass ein später inapplicabler Patch die
Originalquelle unverändert lässt.

Native Testbelege persistent unter `~/ruphish-evidence/20261221-pool-sql-tests/`.
Disposable Compiler-Zwischenprodukte auf tmpfs sind keine Release-Artefakte.
Zu diesem Zwischenstand fehlte noch ein vollständiger Quellbuild samt
frischen Audits, Runtime-Scan und zwei Browser-Piloten. Anfangs lokal nur 3,8 GiB frei; alternativer bereits
freigegebener Buildhost beim SSH-Preflight nicht erreichbar. Eine erneute
Platzprüfung ergab inzwischen 35 GiB freien persistenten Speicher:
Vollbuild lokal über das unveränderte `just ruphish-build` gestartet,
Belege unter `~/ruphish-evidence/20261221-pool-sql-build/`.
Laufendes Buildlog: `~/ruphish-evidence/20261221-pool-sql-tests/full-build.log`.
Kein neues Image veröffentlicht, kein Deployment-Digest geändert.
Readiness-Ursache, Hubble-/Switchover-Abnahme und separate Kampagnen-/
SMTP-Freigaben bleiben offen.

### Vollbuild und gezielter Runtime-Sicherheitsfix

Vollständiger Quellbuild des Phasencodes: Source-Advisory-Gate bestanden,
407 Rust-Tests und 118 UI-Artefakttests bestanden; 74 Rust-Tests ignoriert
und ausdrücklich nicht als bestanden gezählt. Der erste Kandidat wurde
nicht freigegeben: Runtime-HIGH CVE-2026-136270 in vier vorhandenen
glibc-Paketen `2.44-r31`.

Der Nutzer genehmigte ausdrücklich ausschließlich folgende Änderungen
auf `2.44-r34`, keine Advisory-Ausnahme und keine anderen Dependency-Bumps:
`glibc-2.44`, `glibc-2.44-locale-posix`, `ld-linux-2.44`,
`libcrypt1-2.44`. Alle vier exakten Pakete waren im Wolfi-Repository
verfügbar. Pin in `inputs.json`, eigener Runtime-Installationsschritt nach
der unveränderten bisherigen Paketlayer und anschließendes erneuertes
Paketinventory; Runner übergibt die Revision. Regression für den echten
Bash-Runner zunächst RED, danach gesamte Python-Suite 52 PASS.

Der korrigierte Vollbuild verwendet byteidentische Anwendungsbinary und
den bereits erfolgreichen unveränderten nativen/UI-Testlayer weiter;
die 407/118 Tests wurden dabei nicht als neu ausgeführt ausgegeben.
Source-Audits erneut grün: Cargo 666 Pakete ohne Advisory-Diagnosen,
Root-npm drei LOW, UI-npm null Befunde. Runtime 43 Pakete, null Befunde.
Vollständiger Paketvergleich: **nur die vier genehmigten Revisionen geändert**,
keine Pakete hinzugefügt/entfernt und keine anderen Versionsänderungen.

- Image-ID:
  `sha256:60f0f8b6171517f717dbda6acd9427ab71354e09ae59e7a7dbe2a36c821a4188`.
- OCI-Manifestdigest:
  `sha256:6f436987c8f0cafb5c79b1b2fe4fe50fd3cd350240cc41f46f81e545b6dbf78d`.
- Archiv-SHA256:
  `495395d929ffded7673830b4b58be5b3c908e321c22baa4073915af28f3dc719`,
  unabhängig gegen das echte Archiv geprüft.
- Belege: `~/ruphish-evidence/20261221-pool-sql-build-glibc-r34/`.

Piloten #2 und #3 vollständig bestanden: jeweils 10/10 Pflichtfälle,
11/11 Browser-Schritte, PostgreSQL-TLS, Auth/CSRF, Klick/CSV, Ersatz,
Restore, eigenes Cleanup, null externe Sends. Image-ID, Source und alle
sieben Patchidentitäten entsprechen exakt dem geprüften Artefakt.
Belege: `~/ruphish-evidence/20261221-pool-sql-pilot-2/pilot.json`
und `.../20261221-pool-sql-pilot-3/pilot.json`.

Pilot #1 lief parallel zu #2 und scheiterte beim Browserstart mit
`EACCES /e2e/flow.mjs`; sein `failure.json` bleibt erhalten,
Cleanup bestätigt, **kein PASS**. Beide Aufrufe verwenden dieselbe
Browser-Quelldatei mit privatem SELinux-`:Z`-Relabel. Solche Aufrufe
sind daher nicht unabhängig parallelisierbar. Der neue Pilot #3 lief
seriell nach #2 und bestand ohne Abschalten von SELinux oder anderer
Schutzmaßnahmen. Kein App-Defekt aus diesem Harness-Zugriffsfehler abgeleitet.

Der bisherige Build-Runner verwahrt Ausgabedateien erst nach erfolgreichem
Gesamtgate; beim fehlgeschlagenen Runtime-Gate wurden die ursprünglichen
JSON-Berichte durch temporäres Cleanup entfernt. Der identische lokale,
unveröffentlichte Kandidat wurde deshalb in
`~/ruphish-evidence/20261221-pool-sql-runtime-failure/` gesichert und
diagnostisch erneut gescannt. Dies rekonstruiert nicht nachträglich einen
erfolgreichen Release-Beleg; `failure.json` hält den ursprünglichen
Fehlschlag und diese Grenze ausdrücklich fest.

Zusätzlicher unabhängiger Review bestätigte Runtime-Pinning, Paketdelta,
Image-/Archiv-/Sourceidentität und beide erfolgreichen Piloten ohne Funde.

### Veröffentlichung und Rollout-Freigabe 21.12.2026

Der Nutzer hat für `ruphish-prod-abnahme` Veröffentlichung, PR, GitOps-
Rollout nach grüner CI/Review, den kontrollierten CNPG-Switchover
`ruphish-pg-1 → ruphish-pg-2` mit Datenerhalt-/Recovery-Prüfung sowie den
lesenden Hubble-Nachweis freigegeben — **kein SMTP, keine echten
Empfänger, keine öffentliche Landingpage**. Kein pauschaler
Produktions-PASS.

Das unveränderte geprüfte OCI-Archiv (SHA256
`495395d929ffded7673830b4b58be5b3c908e321c22baa4073915af28f3dc719`) wurde
um 14:02:32–14:02:41Z mit `--preserve-digests` unter neuem, vorher als
nicht vorhanden geprüftem Tag veröffentlicht:

`registry.jit-creatives.de/jit/container-rebuilds/ruphish:git-9a7862819653-phase-60f0f8b61715@sha256:6f436987c8f0cafb5c79b1b2fe4fe50fd3cd350240cc41f46f81e545b6dbf78d`

Der alte Tag `git-9a7862819653-diag-0d4d640ec7af` wurde nicht
überschrieben. Registry-Digest über das Tag und Digest-Pull über den
erwarteten Digest entsprechen dem lokal geprüften OCI-Manifestdigest;
Config = Image-ID `60f0f8b6…`. Nicht signiert. Temporäre Registry-Authdatei
entfernt. Secret-freier Veröffentlichungsreport:
`~/ruphish-evidence/20261221T140232857974907Z-registry-publication-phase/report.json`.

Der PR ändert ausschließlich den Deployment-Image-Pin (Tag + Digest) und
die Dokumentation. Bootstrap-Secret, Probes, Mailer-Deaktivierung,
Network-Policy und CNPG-Definition bleiben unverändert. **Merge ist der
Rollout** (Recreate-Strategie, kurze interne Unterbrechung). Danach folgen
Post-Rollout-Prüfung, geplanter Switchover und Hubble-Nachweis als eigene
Abnahmeschritte.

### Geplanter Switchover: Durchführung nach dem Rollout

Umfang (ausdrücklich freigegeben): kontrollierter geplanter Switchover
`ruphish-pg-1 → ruphish-pg-2` — Nachweis, dass der SQLx-Pool des
Phasendiagnose-Builds die DB-Pause ohne App-Neustart übersteht und die
Datenerhalt bleibt. Keine Manifest-Änderung; Operator-Operation mit
Inzident-schreibzugriff (kubectl-Kontext `k-ha`), nur diese eine Mutation.

Voraussetzungen (read-only, vorab dokumentieren):

- Cluster `Cluster in healthy state`, 2/2 ready, Primary `ruphish-pg-1`,
  beide PVCs gesund, `ContinuousArchiving` und `LastBackupSucceeded`
- `systemID`, `timelineID`, `currentPrimary`, WAL-Standpunkte beider
  Instanzen protokollieren

Durchführung:

1. WAL-Standpunkte/Timeline beider Instanzen lesend erfassen.
2. Promotion wie vom Operator vorgesehen (identisch zu
   `kubectl cnpg promote`, die im Cluster nicht installiert ist):
   Status-Subresource-Patch mit `targetPrimary: ruphish-pg-2`,
   `targetPrimaryTimestamp`, `phase: "Switchover in progress"` und
   `phaseReason`.
3. Beobachten: alter Primary führt Checkpoint und ordentlichen Shutdown
   aus (CNPG-Design, `switchoverDelay` Default 3600 s, für diese kleine DB
   deutlich kürzer), neue Primary wird promoted, Timeline +1, alter
   Primary rejoint als Standby.

Abnahmekriterien:

- `currentPrimary: ruphish-pg-2`, `systemID` unverändert, Timeline 2,
  2/2 ready
- App: **kein neuer App-Pod-Neustart**, Readiness bleibt bestehen;
  Phasen-Diagnose-Logs zeigen Pool-Akquise-/SQL-Erwartungen über das
  Ausfallfenster (kein `storage_timeout`-Erstschub allein durch den
  Switchover)
- Datenerhalt: temporäres Read-only-Diagnosekonto wie 21.12. (nur
  Schema-USAGE/SELECT, kurzlebig, danach entfernt) vergleicht
  Kampagnen-/Event-/Empfänger-Zählung und einen Marker vor/nach
- WAL-Archivierung läuft auf dem neuen Primary fort; nächstes Backup
  `completed`

Rückbau/Rollback: Solange die neue Primary noch **nicht** promoted ist,
kann der Switchover mit derselben Mechanik auf `targetPrimary:
ruphish-pg-1` zurückgesetzt werden (Semantik von `promote --force` auf die
aktuelle Primary). Nach vollzogenem Switchover ist `ruphish-pg-2`
Primary; ein Zurückwechseln wäre ein zweiter Switchover, keine
Rückrollung.

### Hubble-Nachweis: Durchführung nach dem Rollout

Read-only-Nachweis für `Hubble-Flüsse und Drops beobachten`: temporärer
Loopback-Port-Forward auf `kube-system/hubble-relay` (80), Hubble-API
lesend abfragen (Flüsse/Drops des Namespace `ruphish`), danach
Port-Forward schließen. Die gerenderte CiliumNetworkPolicy ist kein
Wirksamkeitsnachweis; der Nachweis besteht aus beobachteten Flüssen
(App↔DB:5432, kube-dns) und fehlenden unerlaubten Egress-Flüssen/Drops
mit plausibler Begründung. Ohne Hubble-API-Zugriff: Schritt offen lassen,
nicht mit der gerenderten Policy verwechseln.

## Ergebnisse 21.12.2026: Rollout, Switchover, Hubble

Alle Zeitangaben UTC; Belege unter `~/ruphish-evidence/`.

### Rollout (Merge ist der Rollout)

PR #595 (Head `5614db3`) nach grünem CI per Merge-Queue nach `main`
gemerged, 14:42:25Z (Merge-Commit
`99d5b055773796a65f0361fb5ed0354b610d1948`). ArgoCD hat synchronisiert;
Recreate-Strategie:

- Neues Pod `ruphish-6f94785847-h92zt` (gestartet 14:44:48Z),
  1/1 Ready, 0 Restarts, Node `kellerio-wrk1`; die Pull-Referenz
  enthält exakt den erwarteten Digest
  `sha256:6f436987c8f0cafb5c79b1b2fe4fe50fd3cd350240cc41f46f81e545b6dbf78d`.
- Internes Readiness über temporären Loopback-Port-Forward: 200
  `{"status":"ready"}` in 8,4 ms; Tunnel danach geschlossen.
- Phasen-Interface im Log aktiv: Readiness-WARN-Zeilen tragen `reason`,
  `elapsed_ms`, `storage_phase`, `acquire_ms`, `pool_size`, `pool_idle`.
- Post-Rollout read-only: Cluster `Cluster in healthy state`, 2/2 ready,
  `ContinuousArchiving`/`LastBackupSucceeded` True; Tagesbackup
  `ruphish-pg-20261221024000` `completed` (endWal
  `000000010000000F0000003E`, noch vor dem Switchover auf alter Primary
  entstanden; Archivierung nachfolgender Segmente belegt fortlaufende
  WAL-Ablage). EndpointSlices: RW→`ruphish-pg-2`, RO→`ruphish-pg-1`,
  App-Service auf den neuen Pod.
- Abgrenzung: Die MCP-RBAC sieht keine ArgoCD-Application-Objekte; der
  Rollout ist über die Namespace-Ressourcen (Deployment/Pod/EndpointSlice)
  nachgewiesen.

### Geplanter Switchover `ruphish-pg-1 → ruphish-pg-2`: PASS

Durchgeführt nach obiger Prozedur; einzige Mutation war der Patch auf die
Status-Subresource (äquivalent zu `kubectl cnpg promote`, das im Cluster
nicht installiert ist):

- Auslösen 14:52:12Z; Promotion 14:52:27.9Z (16 s):
  `currentPrimary: ruphish-pg-2`, Timeline 1→2, `systemID`
  unverändert (`7716582544774488086`), Cluster 2/2 ready,
  `Cluster in healthy state`.
- Alter Primary: ordentlicher Shutdown 14:52:14Z (exitCode 0), ab
  14:52:15Z wieder als Standby verbunden (der +1-Restart ist das
  designede Switchover-Verhalten, kein Crash).
- App: **kein neuer App-Pod-Neustart**; genau ein Readiness-503 um
  14:52:19Z, von der neuen Diagnose als `storage_phase="pool_acquire"`
  klassifiziert (`acquire_ms=4`, `pool_size=0`, `pool_idle=0`) — Pool
  erholte sich innerhalb eines Probe-Intervalls, kein `storage_timeout`.
- Datenerhalt (temporäres Read-only-Diagnosekonto, TLS `verify-ca`,
  Schema `ruphish`, Konto danach entfernt): campaigns=2 (1 In progress
  `Abnahme-2026-12-09`, 1 Completed `Abnahme-2026-12-21-CSRF`),
  events=4 mit beiden Markern (Event 2: 2026-12-09T16:59:34Z; Event 4:
  2026-12-21T06:02:04Z, `link_clicked`/`public`), groups=1,
  group_targets=1, pages=1, email_requests=0, settings=1.
- WAL-Archivierung läuft auf der neuen Primary fort: Segment
  `000000020000000F000000D2` archiviert 14:57:33Z;
  `ContinuousArchiving` bleibt True.
- Tagesbackup auf neuer Primary (22.12.): **PASS** — Backup
  `ruphish-pg-20261222024000` `completed`, gelaufen auf `ruphish-pg-2`
  (Barman-ID `20261222T024000`, 02:40:00–02:42:12Z), endWal
  `00000002000000100000005F` auf Timeline 2, archiviert 02:41:59Z
  laut wal-archive-Log der neuen Primary (Schritt 3 oben erfüllt);
  `ContinuousArchiving`/`LastBackupSucceeded` bleiben True. Beleg:
  `~/ruphish-evidence/20261222T031017Z-backup-newprimary.json`.

Beleg: `~/ruphish-evidence/20261221T145212Z-cnpg-switchover-acceptance.json`
(PASS inklusive Grenzen).

### Hubble-Nachweis: PASS (read-only)

Der hubble-ui-REST-Proxy war unbrauchbar (GET 405, POST 502), ein
`hubble`-CLI war nirgends verfügbar (GitHub-Release v1.20.4 ohne Assets,
quay-Tags veraltet). Deshalb minimaler lesender gRPC-Client gegen die
exakten v1.20.4-Protos (`observer.Observer/GetFlows`/`ServerStatus`,
nur `grpcio`, kein Codegen). Zugriff: temporärer Loopback-Port-Forward
`127.0.0.1:18890 → kube-system/svc/hubble-relay:80`, danach geschlossen;
die Relay-API selbst benötigt keine Credentials.

- `ServerStatus`: `hubble-relay v1.20.4+gbeb276d2`, 8 verbundene Nodes,
  Ringpuffer 32760 (auf dem busy cluster saturiert).
- Flüsse mit `FlowFilter{source_pod:[ruphish/],
  destination_pod:[ruphish/]}` (Fenster 15:30:09–15:30:49Z,
  Ringpuffer): **234 Flüsse, lost_events 0, sämtlich `FORWARDED`**:
  44× App-Pod → `ruphish-pg-2:5432` (neue Primary), 29×
  `ruphish-pg-1` → `ruphish-pg-2:5432` (Replikation), der Rest
  namespace-interner Verkehr zwischen den DB-Pods (Port 8000 plus
  ephemere Ports). Null Flüsse aus `ruphish`-Pods zu Zielen außerhalb
  des Namespace in diesem Fenster.
- DNS (separate Abfrage, 15:32–15:33Z): 6 Flüsse `ruphish-pg-1` →
  kube-dns:53 (10.96.0.10 `TRACED` / 10.244.7.214 `FORWARDED`).
- Drops clusterweit im Puffer: 1337, alle host→host
  (`VLAN_FILTERED` 1335× auf mDNS:5353, `UNSUPPORTED_L3_PROTOCOL` 2×),
  **null mit Beteiligung des Namespace `ruphish`**, lost_events 0.

Deutung: Das Drop-Reporting ist nachweislich aktiv (1337 host-seitige
Drops), das Ergebnis „keine Drops in `ruphish`“ ist also belastbar und
kein fehlendes Feature. Die beobachteten Verbindungen entsprechen der
gerenderten Policy (App→DB:5432, kube-dns:53); unerlaubter Egress aus
`ruphish` wurde nicht beobachtet. Abgrenzung: nur Ringpuffer (etwa die
letzten 40 s), kein historisches Fenster; Aufnahme 15:30–15:33Z.

Belege: `~/ruphish-evidence/20261221T153100Z-hubble-acceptance/`
(`hubble-ruphish-flows.json`, `hubble-dns-drops.json`, Abfrageskripte).
