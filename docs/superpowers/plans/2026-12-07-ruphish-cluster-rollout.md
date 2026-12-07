# Ruphish im Cluster: interner Betrieb ohne Versand

**Status:** Entwurf 07.12.2026, **nicht freigegeben**. Nichts davon ist umgesetzt.
Ein Merge des Umsetzungs-PRs rollt über das ApplicationSet automatisch aus;
der Merge ist damit der Rollout.

**Ziel:** Das lokal abgenommene Artefakt (`sha256:18126f69…`, Quelle
`9a786281…`, [Pilot](../../runbooks/ruphish-pilot.md)) intern auf kellerIO
betreiben: CNPG-PostgreSQL mit täglichem Garage-Backup, Netzisolation per
Cilium, Admin nur per Port-Forward, Mailer aus. Nur synthetische Daten.

**Nicht enthalten (je eigene Freigabe):** öffentliche Landingpage, Domain/DNS,
Zertifikate, SMTP samt SPF/DKIM/DMARC, echte Empfänger, OIDC, Kampagnenfreigabe.

## Voraussetzungen (blockieren den Merge)

1. **Image in einer Registry, aus der der Cluster zieht** (separater Schritt
   „Registry-Push/Signatur“). Referenz im Manifest nur per Digest, nie per Tag.
2. **Garage:** eigener Bucket `backup-ruphish` mit eigenem RW-Key ohne
   Owner-Rechte, Quota 10 GiB (Muster `backup-netbox`, Runbook
   `backup-restore.md`). Ohne Bucket scheitert die WAL-Archivierung und
   `pg_wal` wächst; daher kein „suspendiert anlegen“ wie bei GoPhish.
   Anlage macht der Nutzer oder ich nach ausdrücklicher Freigabe.
3. Freigabe dieses Plans und der offenen Entscheidungen unten.

## Offene Entscheidungen

| Punkt | Vorschlag | Alternative |
|---|---|---|
| Registry | `registry.jit-creatives.de` mit Pull-Secret (Muster `kimai/registry-pull.sops.yaml`) | andere Registry; wird im Registry-Plan entschieden |
| CNPG-Instanzen | **2** (Primary + Standby, Anti-Affinity required, Switchover bei Drain; wie `expense-pg`) | 1: weniger Ressourcen, aber Node-Drain = DB-Ausfall und ein weiterer Singleton für den SUC-Preflight |
| Admin-Zugang | nur `kubectl port-forward` auf Pod-Loopback | interner Ingress über NetBird: braucht Zertifikat und Hostnamen, später |
| DB-Netzpolicy | zweiter PR nach Hubble-Beobachtung | sofort mitliefern: höheres Risiko, Replikation/Backup zu brechen |

## Aufbau (`apps/base/ruphish/`, `apps/overlays/main/ruphish/`)

- `namespace.yaml`: `ruphish`, PSA `enforce: restricted` (die App läuft als
  UID 10001 read-only; CNPG-Pods sind restricted-konform).
- `database.yaml`: CNPG `Cluster` `ruphish-pg`
  - `imageName` PostgreSQL 18 mit Digest (Pilot lief auf 18), Renovate-Kommentar.
  - `initdb` Datenbank/Owner `ruphish`; Passwort aus dem von CNPG erzeugten
    Secret `ruphish-pg-app`. Kein SOPS-DB-Passwort nötig.
  - `resources` wie `expense-pg` (100m/256Mi, Limit 512Mi), `storage` 5Gi
    `ceph-rbd`, `max_slot_wal_keep_size: 2GB`, `primaryUpdateMethod: switchover`.
  - Backup: `s3://backup-ruphish/cnpg/` an `http://192.168.23.21:3900`,
    `retentionPolicy: 30d`, gzip; Secret `backup-s3.sops.yaml`.
  - Annotation `argocd.argoproj.io/sync-options: Prune=false,Delete=false`,
    damit ein Quellen- oder Pfadwechsel die DB nicht löscht
    (`docs/learnings/argocd-prune-pvc-bei-quellenwechsel.md`). Neu im Repo
    für CNPG, daher im Kommentar begründen.
  - `ScheduledBackup` täglich, `target: primary`
    (`docs/learnings/cnpg-standby-backup-unarchived-wal.md`), Zeit versetzt.
  - `monitoring.enablePodMonitor: true`; bestehende CNPG-Regeln greifen.
- `configmap.yaml`: dieselbe Konfiguration wie im Pilot, aber
  - beide Listener auf `127.0.0.1` (Admin 3333, Phish 8081). Kein Service,
    kein Ingress, kein NodePort, kein hostPort, kein hostNetwork.
  - `postgres.host: ruphish-pg-rw.ruphish.svc`, `tls: verify_identity`,
    `ca_path` auf das gemountete `ruphish-pg-ca`/`ca.crt`. Ob der
    CNPG-Server-Zertifikat-SAN den Namen enthält, wird im Render und beim
    ersten Start geprüft; ein Fehlschlag bleibt fail-closed (Pilotfall).
  - Keine Geheimnisse in der ConfigMap (Passwort per `password_env`).
- `secret.sops.yaml`: `GOPHISH_INITIAL_ADMIN_PASSWORD`,
  `GOPHISH_INITIAL_ADMIN_API_TOKEN`; nach dem ersten Login wird das Passwort
  in der UI geändert, das Bootstrap-Secret gilt danach nicht mehr (Pilotfall).
- `deployment.yaml`: 1 Replik, `Recreate` (zwei gleichzeitige Instanzen auf
  derselben DB sind nicht getestet), Argument `--disable-mailer`,
  `automountServiceAccountToken: false`, `runAsNonRoot` UID/GID 10001,
  `readOnlyRootFilesystem`, `capabilities.drop: [ALL]`, seccomp
  `RuntimeDefault`, `emptyDir` 32Mi für `/tmp`.
  Probes per `exec /usr/local/bin/ruphish-healthcheck` (im Pilot geprüft),
  weil die Listener nur auf Loopback lauschen.
  Ressourcen aus Pilotmessung (25–88 MiB): Request 50m/128Mi, Limit 256Mi;
  nach einer Woche aus read-only Metriken nachziehen.
- `network-policy.yaml` (PR 1): `CiliumNetworkPolicy` für den App-Pod:
  kein Ingress; Egress nur DNS an `kube-dns` (nur `ruphish-pg-rw.ruphish.svc`)
  und TCP 5432 an die Pods von `ruphish-pg`. Port-Forward läuft über den
  Kubelet in den Pod-Namespace und braucht keine Ingress-Regel.
- Kein HPA, keine Valkey, kein OIDC.

## DB-Netzpolicy (PR 2, nach Beobachtung)

Nach dem Rollout mit Hubble (read-only) eine Woche die tatsächlichen Flüsse der
CNPG-Pods erfassen, dann Policy: Ingress 5432 von App und Schwester-Instanz,
8000 vom Operator (`cnpg-system`), 9187 vom Monitoring; Egress
kube-apiserver, DNS, Schwester-Instanz, Garage `192.168.23.21:3900`.
Abnahme: keine Hubble-Drops, Backup und WAL-Archivierung weiter grün.

## Abnahme im Cluster

Ich prüfe nur lesend; schreibende Schritte (Port-Forward, `cnpg promote`)
führt der Nutzer aus.

1. ArgoCD Synced/Healthy; gerendertes Manifest per `manifest-inspector`:
   Digest gepinnt, keine Services zur App, kein HPA, PSA restricted.
2. CNPG: beide Instanzen bereit, `ContinuousArchiving` true, erstes
   Base-Backup `completed`, Objekte im Bucket.
3. Hubble: App-Pod ohne Egress außer DNS und 5432; keine Antworten auf
   Verbindungsversuche von außen.
4. Per Port-Forward: Bootstrap-Login erzwingt Passwortwechsel; synthetische
   Kampagne mit **ausgeschaltetem** Öffnungstracking (UI-Vorgabe ist an!),
   Mailer im Review als deaktiviert; synthetischer Klick über Port-Forward
   auf 8081; CSV-Export stimmt.
5. Switchover (nur bei 2 Instanzen): Nutzer führt `kubectl cnpg promote` aus;
   App wird ohne Neustart wieder ready, Klickdaten bleiben. Bisher nicht
   getestet: ob Ruphish den Pool nach Primärwechsel selbst erneuert.
6. **Restore:** neuestes Backup per barman-cloud in einen Wegwerf-LXC auf u22
   (nie im Cluster, `docs/learnings/restore-klon-ueber-vpn.md`) zurückspielen und dasselbe
   Image per Podman dagegen starten: Schema-Prüfung besteht, Login mit
   geändertem Passwort, Klick und CSV vorhanden. Physischer Restore erhält
   den Katalog; das Problem der umformulierten CHECK-Ausdrücke aus dem
   logischen `pg_restore` sollte nicht auftreten, wird aber erst damit
   bewiesen. LXC danach löschen.

## Datenschutz und Löschfrist

30 Tage Backup-Retention sind nur der technische Ausgangspunkt. Vor echten
Empfängern Löschfrist für DB, Backups, Exporte und Logs abstimmen und das
Löschen nachweisen; in dieser Phase nur synthetische Daten.

## Rückbau

Overlay per PR entfernen. Wegen `Prune=false,Delete=false` bleibt die DB
bestehen und wird nach Entscheidung des Nutzers gelöscht; Backups laufen
dann nicht mehr, der Bucket bleibt bis zur Löschfrist.

## Risiken

- PostgreSQL-Hostname/SAN oder CA-Pfad passt nicht: App bleibt not-ready
  (fail-closed), kein Datenverlust; Korrektur im PR.
- Fehlerhafte DB-Policy bricht Replikation oder Backup: deshalb getrennt
  und erst nach Beobachtung.
- Ruphish-Version ist nicht releast (Commit-Pin). Updates erfordern neuen
  lokalen Pilot inkl. Restore- und Browserfall.
- UI schaltet Öffnungstracking standardmäßig ein; serverseitig nicht
  erzwingbar. Bis zur Kampagnenfreigabe gilt die Prüfung im Review-Schritt.
