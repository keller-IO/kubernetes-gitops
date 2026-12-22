# Ruphish: erste echte Kampagne — Design

Datum: 2026-12-22. Incident-Kontext: `ruphish-prod-abnahme` ist intern
abgeschlossen (Rollout, Switchover, Hubble, Backup-PASS 22.12.). Dieses
Dokument beschreibt den Übergang in den produktiven Kampagnenbetrieb für
die erste echte Kampagne „Urlaubsplanung 2027".

## Absicht und Warum

Der Kunde hat Kick-off und Empfängerliste; die Simulation soll messen,
wie viele Mitarbeitende einen simulierten Phishing-Link klicken. Die
intern abgenommene Ruphish-Instanz (App, DB-HA, Backups, Netzwerk-Policy)
soll dafür produktiv geschaltet werden — ohne zweiten Stack, ohne
Authentifizierung der Empfänger, mit öffentlicher Landingpage unter der
eigenen Simulationsdomain.

## Nutzerentscheidungen (getroffen)

1. **Erreichbarkeit öffentlich** über `kniff-agentur.de` (eigene Zone auf
   `ns/ns3.jit-creatives.de`).
2. **Versand über den internen Relay mx02** (`192.168.2.209:25` aus dem
   Cluster; öffentlich `87.191.135.42` = `mail04.jitcreatives.de`).
3. **Absender-Domain** `kniff-agentur.de`; SPF-Kette enthält
   `include:jitcreatives.de`, dort steht `ip4:87.191.135.42` — Versand
   über mx02/mail04 besteht SPF bereits (per dig 21.12. verifiziert);
   DKIM-Selector `2023` existiert in der Zone.
4. **Jetzt starten, mit Monitoring**: Die offene
   `storage_timeout`-Ursache wird akzeptiert; die Phasen-Diagnose
   klassifiziert Stalls live, 503s erholen sich in Sekunden.
5. **Inhalt baut der Agent als Vorschlag** (Vorlage + Landingpage);
   Korrektur durch den Nutzer vor dem Start. Empfängerliste kommt vom
   Nutzer/Kunden.
6. **Ansatz A (minimaler GitOps-Delta)** auf der bestehenden Instanz.
7. **SMTP-Authentifizierung über Zugangsdaten** auf mail04 (dediziertes
   Konto, vom Nutzer bereitgestellt; keine Erweiterung von mx02s
   `mx_gateway_trusted_clients` auf die Cluster-Nodes). Zugangsdaten
   ausschließlich im Sending-Profile der App, nie im Repository.
8. **Empfängerliste bis ca. 50** — Versand in kleiner Serie ohne
   Drosselungs-Verfahren; Monitoring bleibt, aber ohne gesonderten
   Lastfall-Run.
9. **Öffentlicher Host 4 Wochen nach Kampagnenende erreichbar**
   (Spät-Klicker zählen), danach Abbau von Ingress + DNS in einem
   eigenen kleinen Docs/Infra-PR.

## Ziele

- Öffentlicher Landingpage-Host `urlaub.kniff-agentur.de` (Vorschlag,
  Name ist Agentenwahl) mit TLS über den bestehenden Weg
  Internet → UDM (80/443 → `192.168.2.246`) → nginx-Ingress.
- Mailer aktiv, SMTP-Sending-Profile auf mx02, Versand ohne
  SMTP-Authentifizierung falls mx02 das Cluster-Netz zu `mynetworks`
  zählt (bei Implementierung verifizieren; sonst Credentials per SOPS).
- Kampagne „Urlaubsplanung 2027" mit echter Empfängerliste startfähig
  **nach** Nutzerfreigabe des Inhalts.
- Monitoring: Gatus-Endpoint auf die öffentliche URL; Bereitschaft der
  App bleibt über existierende Alarms abgedeckt.

## Nicht-Ziele (dieser Umfang)

- Keine Änderung an der Admin-UI-Exposition (`ruphish.jit.services`
  bleibt Allowlist 192.168.0.0/16 + 100.64.0.0/10).
- Kein DKIM/DMARC für `kniff-agentur.de` (SPF genügt für Zustellung;
  DKIM kann später folgen).
- Keine Ursachenbehebung `storage_timeout` (Beobachtung mit
  Phasen-Diagnose).
- Keine zweite Instanz, kein Hetzner-Proxy.
- Keine Vervollständigung der offenen Gates (Credential-Rotation,
  Cookie-Härtung, externes 403, physischer Restore) — bleiben wie
  dokumentiert offen.

## Anti-Ziele

- Admin-UI **niemals** öffentlich exponieren; nur der Phish-Listener
  wird öffentlich erreichbar sein.
- Kein breiter Egress: zur CNPG-Policy kommt **nur** `mx02:25` hinzu;
  Internet bleibt für die App gesperrt.
- Kein Versand an echte Empfänger ohne ausdrückliche, vom Nutzer
  erteilte Startfreigabe der konkreten Kampagne.
- Keine Empfängerdaten im Repository, in Doku oder Logs.

## Ansätze

- **A. Minimaler Delta auf bestehender Instanz (gewählt):** nutzt die
  abgenommene Infrastruktur unverändert; alle neuen Teile sind kleine,
  bewährte Muster (zweiter Ingress ohne Allowlist, rfc2136-Zonenliste,
  CNP-Egress-Regel, Gatus-Block). Kürzester Weg, alle
  Abnahmebelege bleiben gültig.
- B. Zweite Instanz im eigenen Namespace: sauberere Isolation, aber
  doppelter Betriebsaufwand (DB, Backup, Policy) und Teilabnahme neu —
  für diese Größe überdimensioniert.
- C. Hetzner-VM als öffentlicher Proxy mit Tunnel zum Cluster:
  unabhängig von der Heimleitung, aber neue Komponente und neue
  Abhängigkeit, während der UDM-Weg für 42 Hosts etabliert ist.

## Umsetzungsteile (Ansatz A)

0. **Domänen-Registrierung in der App (aus Source-Recon 22.12., statt
   Baustein 7):** Ruphish verwaltet Landing-Domänen als verifizierte
   Ressource: Registrierung über die authentifizierte API, danach
   (a) DNS-TXT `_ruphish-verify.urlaub.kniff-agentur.de` =
   `ruphish-verification=<challenge>` und (b) aktiver HTTPS-Routing-Proof
   des Pods gegen `https://urlaub.kniff-agentur.de/.well-known/ruphish/
   <challenge>`. Kampagnen erfordern eine verifizierte, ``eligible``
   Domäne. Der Phish-Listener validiert den Host **nicht** gegen
   `listen_url` — die Origin wird aus Host/X-Forwarded-Host abgeleitet
   (`crates/ruphish-http/src/interactions.rs`). Kein Source-Patch nötig;
   der 404 im Acceptance-Log 21.12. kam vom nicht registrierten Origin,
   nicht von der Port-Abweichung.
1. **App-Konfiguration** (`apps/base/ruphish/configmap.yaml`,
   `deployment.yaml`): `phish_server.listen_url` von
   `127.0.0.1:8081` auf `0.0.0.0:8081`; `--disable-mailer` aus den
   Args entfernen (Delivery-Worker startet nur ohne dieses Flag);
   `domain_verification.trusted_proxies: ["10.244.0.0/16"]` (die CNP
   erlaubt Port 8081 ohnehin nur ingress-nginx-Pods, das Pod-CIDR als
   Proxy-Vertrauensbereich ist dadurch abgedeckt); für SMTP-zu-mx02
   `admin.allowed_internal_hosts` mit mx02s interner IP
   (`192.168.2.209`), da interne Ziele sonst abgewiesen werden
   (`crates/ruphish-adapters/src/outbound.rs`); optional
   `domain_verification.allowed_networks`/`resolvers`, falls der
   Verifizierungs-Proof über internen Split-Resolution-Pfad laufen soll.
   `trusted_origins` bleibt auf `https://ruphish.jit.services`.
2. **Service + Ingress:** neuer ClusterIP-Service für Port 8081
   (`phish`); neuer Ingress `urlaub.kniff-agentur.de` mit
   `nginx.org/*`-Annotationen, TLS über `letsencrypt-prod`, **ohne**
   Allowlist-Annotation, mit Nginx-Rate-Limit gegen Missbrauch.
   Hostname-Eintrag nach dem Muster in
   `apps/overlays/main/cluster-config.yaml`
   (`host_ruphish_phish: urlaub.kniff-agentur.de`).
3. **TLS/dns01:** `kniff-agentur.de` in die rfc2136-`dnsZones` des
   `letsencrypt-prod`-ClusterIssuers
   (`infrastructure/base/cert-manager/cluster-issuer.sops.yaml`,
   ausschließlich Zonenlisten-Eintrag, keine Secret-Änderung).
4. **DNS (dns01, autoritativ):** Zone liegt auf dns01 (`88.198.107.13`,
   SSH-Zugang vorhanden) als `/etc/bind/dom/kniff-agentur.de.db` mit
   Include-Dateien; Sekundär-dns03 zieht per Zonentransfer (bestehende
   Zone, keine `allow-transfer`-Änderung nötig). Einträge nach dem
   bewährten savar.de-Muster (`savar.de.rr`):
   `urlaub IN CNAME halbe.jit-creatives.de.` (kurz-TTL 300,
   repointbar — statt literal A auf die Telekom-IP, wie es
   eurooffice/radio machen), `_acme-challenge.urlaub IN CNAME
   _acme-challenge.urlaub.kniff-agentur.de.acme.jit-creatives.de.`
   (TXT-Updates landen in der dynamischen Zone `dyn/acme…` auf dns01),
   plus `_ruphish-verify.urlaub IN TXT …` aus der App-Challenge.
   Serial-Bump + `rndc reload`; Registry-Delegation vorab per öffentlichem
   dig belegen.
5. **CiliumNetworkPolicy** (`apps/base/ruphish/network-policy.yaml`):
   Ingress 8081 nur vom ingress-nginx; Egress **nur** zusätzlich
   `192.168.2.209:25` (mx02) und — für den Domänen-Verifizierungs-Proof
   — die öffentliche UDM-IP `87.191.135.42:443` (alternativ
   Split-Resolution siehe Baustein 1). Internet bleibt sonst gesperrt.
6. **Monitoring:** Gatus-Endpoint-Block für
   `https://urlaub.kniff-agentur.de` in
   `apps/base/gatus/values.yaml`. NAT-Hairpin (Cluster → eigene
   öffentliche IP) bei Implementierung messen; Fallback interner Check.
7. **SMTP-Sending-Profile + Inhalt** (App-Daten, per authentifizierter
   API mit vorhandenem API-Key): Sending-Profile `192.168.2.209:25`
   (Auth-Entscheidung siehe offene Nutzerfrage), Vorlage
   „Urlaubsplanung 2027" (deutsch, HR-Stil, Link auf die Landingpage),
   Landingpage als neutrale Informationsseite **ohne**
   Credential-Capture (Kampagne 1 misst Klicks).
8. **Testfolge vor Start:** (a) interner Probe-Versand über den
   öffentlichen Pfad auf ein Postfach des Nutzers (Delivery, Link, TLS,
   Klick-Tracking, CSV; prüft auch DKIM-Signatur von mail04 für
   kniff-agentur.de — Selector `2023` existiert in der Zone), (b)
   Nutzer-Review des Inhalts, (c) Import der Empfängerliste, (d)
   **Start nur nach ausdrücklicher Freigabe.**

## Offen beim Umsetzer (Agentenwahl, im Plan begründen)

- Rate-Limit-Werte und weitere Nginx-Härtung (z. B.
  `nginx.org/limit-rps`, Body-Size).
- Verifizierungs-Proof-Pfad: öffentliche Route mit NAT-Hairpin
  (CNP-Egress `87.191.135.42:443`, UDM-Reflection messen) oder
  Split-Resolution (`domain_verification.resolvers` auf einen internen
  Resolver + `allowed_networks`) — bei der Implementierung messen und
  den einfacheren funktionierenden Weg nehmen.
- Gatus-Prüfpfad (`/` vs. definierter Tracker-Pfad) und Umgang mit
  NAT-Hairpin.
- Ob `letsencrypt-staging` die Zonenliste ebenfalls erhält (Probe-Ordner
  vor Produktionszertifikat, wie es die dns01-Staging-Proben vormachen).

## Entscheidungen vom Builder-Check 22.12. (nachgefragt, jetzt beantwortet)

- **Host-Verhalten des Phish-Listeners:** kein Abgleich mit
  `listen_url`; Origin aus Host/X-Forwarded-Host; Domänen-Registrierung
  mit TXT- und HTTPS-Proof erforderlich. Config-only, kein Source-Patch.
- **BIND-Zugriff:** autoritativ ist dns01 (`88.198.107.13`, SSH möglich);
  web03 (`.11`) trägt nur eine Zonenkopie. Bestehende Zone, Transfers zu
  dns03 laufen.
- **A vs. CNAME:** `urlaub` wird CNAME auf `halbe.jit-creatives.de.`
  (TTL 300, etabliertes Repoint-Muster), kein literales A auf die
  Telekom-IP.
- **mx02-Vertrauen:** `mx_gateway_trusted_clients` enthält heute nur
  `192.168.2.15/32` (Mailman-Alt-Host) — der Cluster ist **nicht**
  vertraut. Entscheidung beim Nutzer (siehe unten).

## Offen beim Nutzer (vor Start der echten Kampagne)

- **SMTP-Zugangsdaten**: dediziertes Konto auf mail04 anlegen/benennen
  und dem Agenten für das Sending-Profile bereitstellen (nur im Prozess,
  nicht im Repo).
- **Freigabe des Kampagnen-Inhalts** (Vorlage + Landingpage) nach
  Review des Vorschlags.
- **Empfängerliste** (bis ca. 50) bereitstellen.
- **Ausdrückliche Startfreigabe der Kampagne.**
- Nach Klick auf den Link: pädagogischer Hinweis auf der Landingpage
  oder stilles Tracking (Vorschlag: still; Capture ausdrücklich nicht).
