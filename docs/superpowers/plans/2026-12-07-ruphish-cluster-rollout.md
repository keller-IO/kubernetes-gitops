# Ruphish im Cluster: interner Betrieb ohne Versand

**Status:** Manifeste unter `apps/base/ruphish/` und `apps/overlays/main/ruphish/`
am 07.12.2026 erstellt und lokal validiert. Garage-Bucket `backup-ruphish`
mit Key `backup-ruphish` (nur RW, Quota 20 GiB nach Runbook-Standard statt
10 GiB) am 07.12. auf Nutzerauftrag angelegt; curl-Prüfung: eigener Bucket
PUT/GET/DELETE 200/200/204, `backups` LIST 403. Abweichungen vom Entwurf: PSA `enforce`
baseline mit warn/audit restricted wie bei expense-tracker (CNPG-Jobs nicht
geprüft); kein DNS-L7-Filter (Suchdomänen); Probes per `httpGet` auf 3333,
weil der Admin-Listener ohnehin auf der Pod-Adresse lauscht; CNPG-Image
`18.7-…-system-bookworm` per Digest, weil das In-Tree-Barman die
barman-cloud-Werkzeuge braucht (fünfter Kandidat für die Plugin-Migration vor CNPG 1.31).
Entscheidungen des Nutzers am 07.12.: 2 CNPG-Instanzen, Admin über internen
Ingress (NetBird), DB-Netzpolicy erst im zweiten PR, Garage-Bucket legt der
Nutzer an, Registry `registry.jit-creatives.de`, Host `ruphish.jit.services`.
Ein Merge des Umsetzungs-PRs rollt über das ApplicationSet automatisch aus;
der Merge ist damit der Rollout.

**Ziel:** Das lokal abgenommene Artefakt (`sha256:18126f69…`, Quelle
`9a786281…`, [Pilot](../../runbooks/ruphish-pilot.md)) intern auf kellerIO
betreiben: CNPG-PostgreSQL mit täglichem Garage-Backup, Netzisolation per
Cilium, Admin nur intern per Ingress (NetBird/LAN), Mailer aus. Nur synthetische Daten.

**Nicht enthalten (je eigene Freigabe):** öffentliche Landingpage, Kampagnen-Domain/DNS,
SMTP samt SPF/DKIM/DMARC, echte Empfänger, OIDC, Kampagnenfreigabe.

## Voraussetzungen (blockieren den Merge)

1. ~~Image in der Registry~~ **erledigt 07.12.2026:**
   `registry.jit-creatives.de/jit/container-rebuilds/ruphish:git-9a7862819653@sha256:bb30b942917afffbac1f45349414f48de382f5f0ca8aac03a079ce8f28cbb1e6`,
   unverändert aus dem geprüften OCI-Archiv (`skopeo copy --preserve-digests`),
   Registry-Digest = geprüfter Manifestdigest, Config = Image-ID `18126f69…`.
   Nicht signiert. Pull-Secret wie bei kimai (gilt für `jit/container-rebuilds`).
2. **Garage:** eigener Bucket `backup-ruphish` mit eigenem RW-Key ohne
   Owner-Rechte, Quota 10 GiB (Muster `backup-netbox`, Runbook
   `backup-restore.md`). Ohne Bucket scheitert die WAL-Archivierung und
   `pg_wal` wächst; daher kein „suspendiert anlegen“ wie bei GoPhish.
   Anlage macht der Nutzer und übergibt Key-ID/Secret für `backup-s3.sops.yaml`.
3. Freigabe dieses Plans und der offenen Entscheidungen unten.

## Entscheidungen

Getroffen (07.12.): **2 CNPG-Instanzen** (Primary + Standby, Anti-Affinity
required, Switchover bei Drain; wie `expense-pg`), **interner Ingress**,
**DB-Policy im zweiten PR**, **Garage durch den Nutzer**,
**Registry** `registry.jit-creatives.de/jit/container-rebuilds/ruphish`
(Pfad wie die kimai-/roundcube-Rebuilds) mit Pull-Secret nach Muster
`kimai/registry-pull.sops.yaml`, Referenz `<tag>@sha256:<Digest nach Push>`,
**Host** `ruphish.jit.services` als `host_ruphish` in `cluster-config.yaml`
(bewusst gewählt, obwohl der Name über CT-Logs öffentlich sichtbar ist).

Noch offen (Vorschlag gilt, wenn nichts anderes entschieden wird):

| Punkt | Vorschlag | Alternative |
|---|---|---|
| Cookie-Schutz hinter TLS-Proxy | HSTS am Ingress, App mit `use_tls: false` wie im Pilot (siehe unten) | Ende-zu-Ende-TLS bis zur App: `Secure`/`__Host-`-Cookies, braucht internes Zertifikat und einen neuen lokalen Pilotfall |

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
  - Admin auf `0.0.0.0:3333` (nur über Service/Ingress erreichbar, siehe
    Policy), `admin_server.trusted_origins: ["https://<host>"]`, wie im
    Upstream-Dokument „Network access and HTTPS“ für HTTP-Upstreams verlangt.
  - Phish-Listener bleibt auf `127.0.0.1:8081`: kein Service, kein Ingress;
    synthetische Klicks nur per Port-Forward. Kein NodePort, hostPort,
    hostNetwork.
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
- `service.yaml`: `ClusterIP`, nur Port 3333.
- `ingress.yaml`: Muster `phpmyadmin`/`ciso-assistant`: `nginx`,
  `letsencrypt-prod`, `nginx.org/redirect-to-https`, HSTS, Host aus
  `cluster-config.yaml`. Allowlist per `server-snippets`:
  `100.64.0.0/10` (NetBird) und `192.168.0.0/16` (LAN), `deny all`;
  **nicht** `10.0.0.0/8` (kein Pod-Zugriff nötig). LAN bleibt nötig, weil
  `*.jit.services` auf die LAN-Adresse `.246` auflöst und ein NetBird-Routing-Peer
  mit Masquerade die Quelladresse auf seine LAN-IP umschreibt; ob sich das auf
  NetBird allein einengen lässt, klärt Abnahmeschritt 4.
- Cookies: Ruphish setzt `Secure` und das `__Host-`-Präfix nur bei
  `admin_server.use_tls: true` (`crates/ruphish-http/src/auth/mod.rs`). Hinter dem
  TLS-terminierenden Ingress mit HTTP-Upstream fehlen sie. HSTS am Ingress
  verhindert, dass der Browser die Cookies je über HTTP sendet; Port 80 leitet
  nur um. Restrisiko siehe Entscheidungen.
- `network-policy.yaml` (PR 1): `CiliumNetworkPolicy` für den App-Pod:
  Ingress nur von den `ingress-nginx`-Pods auf TCP 3333 (Muster `litellm`);
  Egress nur DNS an `kube-dns` (nur `ruphish-pg-rw.ruphish.svc`)
  und TCP 5432 an die Pods von `ruphish-pg`. Port-Forward (nur für den
  Phish-Listener) läuft über den Kubelet in den Pod-Namespace und braucht
  keine Ingress-Regel.
- Kein HPA, keine Valkey, kein OIDC.

## DB-Netzpolicy (PR 2, nach Beobachtung)

Nach dem Rollout mit Hubble (read-only) eine Woche die tatsächlichen Flüsse der
CNPG-Pods erfassen, dann Policy: Ingress 5432 von App und Schwester-Instanz,
8000 vom Operator (`cnpg-system`), 9187 vom Monitoring; Egress
kube-apiserver, DNS, Schwester-Instanz, Garage `192.168.23.21:3900`.
Abnahme: keine Hubble-Drops, Backup und WAL-Archivierung weiter grün.

## Abnahme im Cluster

Ich prüfe nur lesend; schreibende Schritte (Port-Forward, `cnpg promote`,
Logins) führt der Nutzer aus.

1. ArgoCD Synced/Healthy; gerendertes Manifest per `manifest-inspector`:
   Digest gepinnt, nur Service 3333, kein HPA, PSA restricted.
2. CNPG: beide Instanzen bereit, `ContinuousArchiving` true, erstes
   Base-Backup `completed`, Objekte im Bucket.
3. Hubble: App-Pod ohne Egress außer DNS und 5432; Ingress nur von
   ingress-nginx auf 3333.
4. Zugriff: über NetBird HTTP 200 auf `/health/ready`; von extern (z. B.
   Hetzner) mit gesetztem Host-Header 403; Antwort mit HSTS-Header. Im
   Ingress-Log die tatsächliche Quell-IP des NetBird-Clients ablesen und
   danach entscheiden, ob `192.168.0.0/16` enger werden kann.
5. Über den Ingress: Bootstrap-Login erzwingt Passwortwechsel; synthetische
   Kampagne mit **ausgeschaltetem** Öffnungstracking (UI-Vorgabe ist an!),
   Mailer im Review als deaktiviert; synthetischer Klick über Port-Forward
   auf 8081; CSV-Export stimmt. Keine CSRF-Fehler (prüft `trusted_origins`).
6. Switchover (nur bei 2 Instanzen): Nutzer führt `kubectl cnpg promote` aus;
   App wird ohne Neustart wieder ready, Klickdaten bleiben. Bisher nicht
   getestet: ob Ruphish den Pool nach Primärwechsel selbst erneuert.
7. **Restore:** neuestes Backup per barman-cloud in einen Wegwerf-LXC auf u22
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

- Die Admin-Anmeldung ist aus LAN und NetBird erreichbar statt nur per
  Port-Forward. Schutz: Allowlist, starkes Passwort nach Bootstrap,
  Login-Limiter von Ruphish. Kein OIDC in dieser Phase.
- Session-Cookies ohne `Secure` (siehe Aufbau); HSTS ist die Abhilfe.

- PostgreSQL-Hostname/SAN oder CA-Pfad passt nicht: App bleibt not-ready
  (fail-closed), kein Datenverlust; Korrektur im PR.
- Fehlerhafte DB-Policy bricht Replikation oder Backup: deshalb getrennt
  und erst nach Beobachtung.
- Ruphish-Version ist nicht releast (Commit-Pin). Updates erfordern neuen
  lokalen Pilot inkl. Restore- und Browserfall.
- UI schaltet Öffnungstracking standardmäßig ein; serverseitig nicht
  erzwingbar. Bis zur Kampagnenfreigabe gilt die Prüfung im Review-Schritt.
