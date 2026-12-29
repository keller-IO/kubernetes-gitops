# Learnings

Destillierte Erkenntnisse aus Operationen, die nicht beim ersten Versuch funktioniert haben.
Format und Kriterien: siehe AGENTS.md → „Operational Learnings".

- [Ruphish: Quellbuild und lokaler Pilot](ruphish-source-build-and-local-pilot.md) —
  getrennte Cargo/npm/OS-Abdeckung, nachvollziehbare Sicherheits-Patches,
  minimale geprüfte Runtime und Run-Label-sicheres Cleanup bei Abbruch.
- [Ruphish: geordneter Sourcepatch-Preflight](ruphish-ordered-source-patch-stack.md) —
  abhängige Folgepatches zuerst in einer isolierten Kopie prüfen;
  ein späterer Fehler darf die Buildquelle nicht teilweise verändern.

- [Talos: sichere Drains und Homelab-Learnings](talos-upgrade-drain-safety.md) —
  SUC ohne Self-Block, echte Recovery-Pausen, CNPG-/Webhook-Gates und getrennte
  Aktivierung nach Cluster-Abnahme.

- [Agent-Guardrails](agent-command-guardrails.md) — Agenten arbeiten via GitOps/PR;
  Live-Cluster-Zugriff bleibt read-only und CI blockiert gefaehrliche Automationsmuster.
- [MCP-Abnahme: namespaced Rechte](mcp-abnahme-namespaced-rechte.md) —
  Healthy ersetzt keine Backup-/Policy-Abnahme; begrenzte Leserechte statt
  globaler RBAC-Erweiterung, Rendern ohne echte Secrets in Logs.
- [Alertmanager-Mail durch Rspamd abgewiesen](alertmanager-mail-rspamd-rejection.md) — SMTP-Handshake und gueltige Konfiguration belegen keine Zustellung; langer Standardbetreff und fehlender Klartextteil loesten den Spamfilter aus.
- [vmalert query bursts can exceed VMSingle's short queue](vmalert-query-queue-429.md) — kurze Queue-Timeouts koennen bei temporaeren Suchspitzen 429-Fehler erzeugen; Fehlerzaehler und VMSingle-Speicher gemeinsam beobachten.
- [ArgoCD dauerhaft OutOfSync](argocd-dauerhaft-outofsync.md) — nicht Drift, sondern
  vom API-Server/Operator ergaenzte Default-Felder (`volumeMode`, `nodePort`, `caBundle`).
- [ceph-csi 3.18 crasht auf x86-64-v2-VMs](ceph-csi-x86-64-v3.md) — Images ab v3.18
  verlangen x86-64-v3, die Node-VMs bieten das nicht; Nodeplugin-Crash blockierte das
  RBD-Volume, Goloom fiel mit Multi-Attach aus. Charts auf 3.17.x gehalten.
- [Collabora-HPA skalierte auf 55 Replicas](collabora-hpa-runaway.md) — Chart-Default-HPA
  ignorierte replicaCount und legte am 28.07.2026 ArgoCD, cert-manager und ceph-csi lahm.
- [CNPG-Backup-Queue bleibt nach WAL-Archivfehler blockiert](cnpg-wal-archive-backup-queue-deadlock.md) — nach behobenem Archivzugriff können sieben Backup-CRs in `walArchivingFailing` den nächsten ScheduledBackup blockieren; eng begrenzte Status-Recovery und vollständige Nachkontrolle.
- [CNPG-Backup auf dem Standby endet in nicht archiviertem WAL](cnpg-standby-backup-unarchived-wal.md) — bei
  schreibruhigen Clustern bleibt das Ende-WAL ungesichert, obwohl der Backup-Status `completed` ist;
  `target: primary` am ScheduledBackup.
- [Cloud-dev Proxy-Cutover](cloud-dev-proxy-cutover.md) — Single-File-Bind-Mounts
  folgen keinem atomaren Host-Rename; Nextcloud muss zusaetzlich dem Pod-CIDR
  des neuen Proxy-Hops vertrauen.
- [EuroOffice-Connector behält transiente Verbindungsfehler](eurooffice-stale-settings-error.md)
- [Garage: mdadm-Prüflauf im Backup-Fenster](garage-mdcheck-backup-window.md) — zufälliger `mdcheck` auf dem HDD-RAID unter Garage/PBS ließ CNPG-Backups in Timeouts laufen; Prüfung per Pod-Log und Host-Journal statt nur per Backup-Status.
- [Externes CephFS nach Node-Stall](external-cephfs-client-stall-recovery.md) — Node
  und Mount koennen gesund wirken, obwohl die MDS-Session verworfen wurde; erst
  ein echter Cross-Node-I/O-Test bestaetigt die Recovery.
- [NIC 5.x verwirft Ingress bei ungueltiger Annotation](nginx-ingress-5x-annotation-strictness.md)
  — `proxy-buffering: "off"` statt `"false"` legte radio.jit.services still auf 404.
- [Flurfunk: DNS/TLS-Kette mit drei unabhaengigen Fehlern](flurfunk-dns-and-http01-chain.md)
  — kaputte BIND-Zonen-Stanza, negatives dnsmasq-Caching, und HTTP-01 kollidiert
  mit dem eigenen Ingress beim nginx.org-Controller (Fix: DNS-01 statt Mergeable-Ingress).
- [mariadb-operator: stufenweises Upgrade](mariadb-operator-stufenweises-upgrade.md) —
  Renovate schlug 0.38.1 → 26.10.1 in einem Sprung vor; upstream verbietet das
  Überspringen bis 25.10, und der CI-Pilot testet keine MariaDB.
- [Mastodon: Migration ohne lock_timeout staut die Datenbank](mastodon-migration-lock-stau.md) —
  ein `ALTER TABLE accounts` wartete hinter einem 14-minütigen View-Refresh des
  Schedulers, alle `accounts`-Abfragen stauten sich dahinter; fünf Minuten Ausfall
  beim 4.6.9-Upgrade. Hooks setzen jetzt `lock_timeout` mit Wiederholung.
- [Restore-Klon im Cluster zieht das Backup über VPN und WAN2](restore-klon-ueber-vpn.md) —
  `mastodon-pg-klon` lud am 24.10.2026 25 GB aus Garage über die IPsec-Strecke auf WAN2,
  zeitgleich fielen alle Dienste auf WAN2 aus. Messungen laufen jetzt auf einem LXC
  neben Garage; `guardrails.sh` verlangt für Restores aus Garage eine Freigabe.
- [Mastodon: Spam-Anmeldungen nutzen jit.social als Mailversender](mastodon-anmeldespam-mailversand.md) —
  Bots melden sich trotz Freigabepflicht an, weil die Bestätigungsmail sofort rausgeht;
  der `UserCleanupScheduler` löscht sie nach 7 Tagen, die Zahl lokaler Accounts schwankt
  deshalb täglich (sah beim 4.7.3-Upgrade wie Datenverlust aus).
- [Mastodon: Remote-Cache nach dem Cutover](mastodon-remote-cache-nach-cutover.md) —
  nicht migrierter Cache hinterlaesst DB-Verweise ohne Datei (RGW meldet 403 statt
  404); `media remove --prune-profiles` laesst Anhaenge aus; `/tmp`-emptyDir bricht
  Ruby-Downloads.
- [root-app.yaml: eigene include-Liste greift nicht automatisch](root-app-self-reference-not-auto-applied.md)
  — eine neue Application in der include-Liste braucht nach dem Merge einen
  einmaligen manuellen `kubectl apply -f clusters/main/root-app.yaml`.
- [Paperless-CLI ausserhalb von s6](paperless-cli-without-s6.md) — die
  Convenience-Wrapper erwarten `/init`; Kubernetes-Jobs rufen `manage.py`
  stattdessen explizit als Benutzer `paperless` auf.
- [Roundcube: pgloader-Schema-Typen](roundcube-pgloader-schema-types.md)
- [Mailman: Volltextindex nach Datenmenge planen](mailman-whoosh-reindex-performance.md)
  — gleich grosse ID-Shards fuehrten bei 4,3 GiB ungleich verteiltem Mailtext zu
  einem System-OOM; lokales Scratch, Byte-Limits, persistente Checkpoints und
  ein Xapian-Benchmark sind der belastbare Weg.
- [Yealink T46S: OEM-Firmware blockiert Remote Phone Book](yealink-t46s-oem-phonebook.md)
  — funktionierender Fallback ist der einmalige Import ins lokale Telefonbuch.
- [*.jit.services: DNS-01 macht Wildcard-Namen unauflösbar](wildcard-dns01-empty-non-terminal.md)
  — `_acme-challenge.<name>` macht `<name>` zum leeren Knoten, die Wildcard greift nicht;
  `NODATA` bleibt bis zu 3600 s im Cache. Fix: expliziter A-Record je Name.
- [ArgoCD: Bootstrap-Reste von Dex und Notifications](argocd-bootstrap-reste-dex-notifications.md)
  — der Tofu-Bootstrap (Chart 9.5.21) liess beide an; ohne Tracking-ID prunt
  `infra-argocd` sie nicht, auch Helm-eigene Felder in `argocd-cmd-params-cm`
  bleiben. Aufraeumen per Hand, Bootstrap-Values angleichen.
- [ArgoCD prunt die PVC beim Quellenwechsel](argocd-prune-pvc-bei-quellenwechsel.md)
  — Umstellung auf eine Multi-Source-Application loeschte `goloom-data`; PVCs
  zustandsbehafteter Apps gehoeren mit `Prune=false,Delete=false` in den eigenen Base.
- [Goloom: SQLite nach Postgres](goloom-sqlite-nach-postgres.md) — kein Upstream-Werkzeug;
  JSON-Export, typgenaue Casts (`''` -> `NULL`, JSON -> `text[]`), eine Transaktion mit
  Zeilenpruefung, Umstellung per PreSync-Hooks.
- [CNPG: Managed Role bleibt nach `ensure: absent` hängen](cnpg-managed-role-drop-kein-retry.md)
  — `DROP ROLE` scheiterte, solange der Rolle die DB gehörte, und CNPG wiederholt
  den Abgleich erst bei einer Änderung an `managed.roles`. Rückbau: erst die DB, dann die Rolle.
