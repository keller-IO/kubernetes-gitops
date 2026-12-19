# Ruphish: Produktionsblocker 1–3

## Auftrag und Betriebsfreigabe

Am 10.12.2026 beauftragte Ingo die Umsetzung von:

1. Rotation exponierter Registry-, Garage- und Bootstrap/API-Zugänge.
2. Physischem Restore sowie geplantem Switchover mit Datenerhalt.
3. Klärung oder belastbarer Bewertung der wiederkehrenden Readiness-503.

Der Incident **`ruphish-prod-abnahme`** ist ausdrücklich freigegeben:
notwendige Admin-Aktionen, Wegwerf-LXC auf u22, kurze Ruphish-Unterbrechungen
und Umstellung **bestätigter** Mitnutzer des exponierten Registry-Zugangs.
Diese Freigabe ersetzt die verbrauchte einmalige SQL-Freigabe vom 09.12.
Sie erlaubt keine sonstigen Cluster-/Hoständerungen.

Keine echten Empfänger, kein Mailversand, keine öffentlichen Landingpages,
keine Löschung vorhandener Backups. Keine pauschale Produktionsfreigabe.
Logins, Passwortwahl und 2FA im echten Browser bleiben beim Menschen.

## Nachgewiesener Ausgangsstand

- Git-Basis beim Beginn: `origin/main` `d020d52`.
- Synthetische Kampagne 1, Empfänger `synthetic@example.test`, Klick-Event 2
  um `2026-12-09T16:59:34Z`; UI/API/CSV stimmen überein, keine Zustellung.
- 09.12.: 40 Readiness-503 seit 07.12.; kein weiterer App-Neustart nach
  den vier Erststart-Abbrüchen. Acht idle/ClientRead-Verbindungen sind nur
  eine unauffällige Momentaufnahme, keine Ursachenklärung.
- 10.12., erneute MCP-Prüfung: alle drei Pods bereit, keine zusätzlichen
  Neustarts; aggregierter Event-Zähler inzwischen 51. Tages-Backup vom
  10.12. 02:40 ist completed, liegt aber vor der geplanten Rotation.
- Gepinnter Upstream `9a78628196533f7e09301a16f8133f4e9b73b3ca`:
  interner Readiness-Timeout 1 s einschließlich Poolzugriff; konkurrierende
  Readiness-Abfragen scheitern sofort. Kubelet-Timeout 2 s.
- Hubble-Stichprobe: DNS 53, DB 5432 und Ingress/Host 3333 forwarded;
  keine angezeigten Drops im betrachteten Fenster. Kein historischer Beweis.
- 10.12.: Garage-Bucket `backup-ruphish`, 77,7 MB/775 Objekte,
  Quota 20 GiB; bisheriger RW-Key noch zugelassen.
- Registry-Authority laut HTTP-Challenge:
  `https://gitlab.jit-creatives.de/jwt/auth`.
- u22 ist `192.168.23.5`, erreichbar über SSH-Jump
  `root@192.168.23.19`. Vorprüfung fand nur CTs 2000, 8004, 8020 und 8021.
  Freie CT-ID/IP und Kapazität werden vor Anlage erneut geprüft.

## Ansätze und Entscheidung

**Gewählt:** gestaffelte Rotation (neu, prüfen, umstellen, alt widerrufen),
evidenzbasierte Diagnose, danach physischer Restore außerhalb des Clusters
und zuletzt kontrollierter Switchover.

Sofortiger Widerruf vor dem Umschalten riskiert Backup-/Pull-Ausfälle.
Nur ein neues SOPS-Secret anzulegen, während alte Zugänge aktiv bleiben,
schließt die Exposition nicht. Ein Restore im Cluster belastet unnötig
VPN/Ceph und ist durch das bestehende Learning ausgeschlossen.
Blindes Erhöhen von Probe-Timeouts würde die 503-Ursache nicht beweisen.

## Paket A: Zugangsdaten

- Sechs Registry-Secrets sind Kandidaten, keine nachgewiesenen Mitnutzer:
  ruphish, kimai, roundcube, expense-tracker, jitmgmt, jitmgmt-staging.
  Nur intern entschlüsseln/vergleichen; Ausgabe ausschließlich Pfad und
  Übereinstimmung. Authority-Metadaten zusätzlich auf weitere Nutzer prüfen.
- Neue minimale Registry-Rechte für betroffene Image-Pfade, Umschalten per
  SOPS/PR. Registry-Manifestzugriff muss ohne Image-Cache funktionieren.
  Alte Credentials danach bei der Authority widerrufen und negativ prüfen.
- Garage: neuer separater RW-Key ausschließlich auf `backup-ruphish`,
  kein Owner. CNPG-Ladeverhalten vor Cutover anhand der eingesetzten
  Operator-Version prüfen. Keine spekulativen DB-Restarts.
  Erst nach erfolgreicher Archivierung und frischem Base-Backup den alten
  Key sperren/löschen; anschließend alte Anmeldung negativ testen.
- Aktive App-Zugänge getrennt vom Bootstrap-Secret behandeln. Passwort über
  My account durch den Nutzer wechseln; API-Key über den dokumentierten
  Reset erneuern. Alte Anmeldung/API-Berechtigung tatsächlich ablehnen.
  Neue Bootstrap-Werte SOPS-verschlüsselt; Restart darf alte Zugänge nicht
  wieder aktivieren. DB-Zugangsdaten wurden nicht exponiert und sind hier
  kein zusätzlicher Rotationsauftrag.

Secret-Werte gehen niemals in Chat, Toolausgaben, Git-Diffs, Shell-Argumente,
Tracebacks oder Reports. Verarbeitung über kontrollierte Pipes/Prozesse;
falls eine Datei nötig ist: außerhalb Git, Verzeichnis 0700, Datei 0600.
Keine unredigierten Account-Responses (`api_key`) oder KSOPS-Renderausgaben.
Alte Secrets sind nach Widerruf **kein** Rollback: nötigenfalls erneut neue
Credentials ausstellen und vorwärts korrigieren.

## Paket B: Readiness

Zuerst vorhandene Probes, Events, SQL-Wartezustände ohne Querytext,
Node-/Storage-Zustand und CNPG-Logs zeitlich korrelieren. Kein zusätzlicher
Readiness-Dauerpoller. Kein zweiter konfigurierter Monitor ist bisher bekannt.

Falls diese Daten nicht trennen: minimaler getesteter Diagnose-Patch auf
dem gepinnten Source mit festen Grundcodes und monotoner Dauer, ohne
SQL-/Credential-/Teilnehmerinhalte und ohne Änderung der 1-s-Semantik.
Rebuild, vollständige Source-/Runtime-Gates und lokaler Pilot bleiben Pflicht.
Nur der Fehlergrund wird geloggt, keine erfolgreiche Probe pro 10 s.

Ein Ursachenfix folgt erst einem beobachteten Fehlerpfad und einem
reproduzierenden Test. Änderungen an Deadline/Pool/Storage werden nicht
vorsorglich gebündelt. Eine bewusst akzeptierte Restunsicherheit benötigt
eine gesonderte menschliche Entscheidung; sie heißt nicht „behoben“.
Nach einem Fix 24 h bestehende Probe-/Event-/Restart-Daten beobachten,
ohne einen zweiten Health-Poller zu erzeugen.
Eine negative Langzeitabnahme verlangt vollständige Fehlererfassung:
vorhandene kubelet-Probezähler pro Pod-UID oder nachweislich vollständige
klassifizierende Prozesslogs über das gesamte Fenster, dazu stabile
Pod-/Container-Identität und Ready-/Restart-Belege. Monitoring wird in
5-Minuten-Buckets auf Abdeckung geprüft; fehlende Buckets, unerklärte
Counter-Resets oder Log-Lücken lassen Punkt 3 **OFFEN**. Kubernetes-Events
allein sind wegen Aggregation/Ablauf ausdrücklich kein Negativnachweis.

## Paket C: Restore und Switchover

- Nach Rotation neues Primary-Base-Backup und dessen archiviertes End-WAL
  belegen. Baseline von Kampagne/Klick/CSV und tatsächlich eingesetztem
  App-/PG-Digest festhalten; kein künstlicher Produktionsdaten-Import.
- Das Restore-Backup entsteht zwingend nach **allen** aktiven Passwort-/
  API-Rotationen und deren Restart-Negativtests. Ein vorheriges Backup zum
  S3-Cutover-Nachweis genügt dafür nicht. Auch im Klon müssen exponierte
  alte Zugänge abgelehnt und die neuen akzeptiert werden.
- Physischer Barman-Restore im neuen unprivilegierten LXC auf u22,
  local-zfs, höchstens 2 CPUs, keine Cluster-PVCs und kein Archivieren aus
  dem Klon. Eigener temporärer S3-Key nur lesend; Schreibversuch muss 403
  liefern. Nur die eigene Testmarke darf für den negativen Test verwendet
  werden, keine Bestandsobjekte.
- Builder-Entscheidung: 2 CPUs, 2 GiB RAM, kein Swap, 20 GiB local-zfs.
  Vor Anlage mindestens 3 GiB MemAvailable und 25 GiB lokaler Platz, keine
  konkurrierenden schweren PBS/Garage-Jobs. Freie ID über Proxmox-Next-ID,
  LAN-IP über DHCP statt Übernahme historischer statischer IPs.
  Fehlt Kapazität/Lease, anhalten. Aktuelle Vorprüfung: etwa 3,4 GiB
  MemAvailable; dies ist keine Reservierung.
- PG-Major und erforderliche Recovery-Parameter gegen Quelle/Backup prüfen.
  Controllerabhängige CNPG-Konfiguration nur **im Klon** ersetzen.
  Produktions-DB nie ändern, Klon nie an Produktions-Services anschließen.
- Dasselbe produktive App-Image, Mailer aus, isoliertes Container-Netz,
  Adminzugriff nur über lokalen Tunnel. Klon-eigene TLS-/DB-Zugangsdaten;
  keine Abschwächung von produktivem `verify_identity`.
- Restore besteht erst bei Schema-Start, Login mit geändertem Passwort,
  gleicher Kampagne, gleichem Klick und übereinstimmendem CSV. Keine
  Umgehung des strikten Schema-Checks.
- Switchover erst nach Restore-PASS, gesunden zwei Instanzen und
  abgegrenztem Readiness-Risiko. Ein geplanter Promote auf den gesunden
  Standby, kein erzwungener Failover und kein gleichzeitiger App-Rollout.
  Pool-Recovery ohne App-Neustart, Datenerhalt, neuer RW-Endpunkt und
  funktionierende Archivierung nach Timeline-Wechsel sind Pflicht.
- Bei Fehlschlag Belege sichern und anhalten; keine Promote-/Restart-
  Schleifen. Ein notwendiger App-Restart ist Rettung, kein bestandenes Gate.
- Cleanup nur anhand zuvor gesicherter IDs/Labels dieses Incidents:
  eigener LXC, eigene Container und temporärer Restore-Key. Bestehende
  CTs, Bucket-Inhalte und Produktionsressourcen bleiben erhalten.

## Lieferung und Nachweise

Drei separate Pläne/Review-Gates. Manifeste und Secrets per GitOps/PR mit
`just validate`, CI und unabhängigem Review. Zulässige Live-Schreibschritte
auf benannte Key-/Backup-/Switchover-/Test-Ressourcen beschränken und
protokollieren. Operative Skripte benötigen Incident-/Ziel-Gates und
`guardrails: allow-live-mutation` nur an tatsächlich freigegebenen Befehlen.

`docs/PRODUCTION-READINESS.md` und das Cluster-Runbook führen PASS/FAIL/OFFEN
mit UTC-Zeiten, Digests und nichtgeheimen IDs. Reports nach
`192.168.23.19:/root/ansible/kellerio-docs/` kopieren. Fehlt Zugang zur
Credential-Authority oder muss der Nutzer einloggen, sicher übergeben und
den betreffenden Teil als blockiert melden, nicht als erledigt.
