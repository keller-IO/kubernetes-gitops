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

- [ ] Post-Rollout-MCP-Prüfungen einschließlich Base-Backup/endWal.
- [ ] Hubble-Flüsse und Drops beobachten; gerenderte Policy ist kein
  Wirksamkeitsnachweis. DB-Policy bleibt separat nach Beobachtung.
- [ ] Externes 403 und tatsächliche Quell-IP/Allowlist erneut nachweisen.
- [ ] Bootstrap-Passwortwechsel sowie synthetische UI/Klick/CSV-/CSRF-Abnahme,
  Öffnungstracking AUS, nur `@example.test`.
- [ ] Geplanter Switchover: Pool-Recovery ohne App-Neustart und Datenerhalt.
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

## Rendern ohne Geheimnisse in Logs

`scripts/render.sh` ruft KSOPS auf und kann mit lokalen Schlüsseln echte
Secrets entschlüsseln. Nicht ungefiltert in Terminal-, Tool- oder CI-Logs
ausgeben. Ein solcher Aufruf hat am 08.12. Secrets in die Toolausgabe
geschrieben; keine Werte in Dokumentation oder PR übernehmen.

Für Validierung `nix develop --command just validate` verwenden: dessen
`scripts/ci/render-all.sh` erzeugt synthetische SOPS-Payloads mit einem
temporären Testschlüssel. Die RBAC-Regressionstests rendern eine temporäre
App-Kopie ohne Secret-Generator. Beides benötigt keine Produktionsschlüssel.
