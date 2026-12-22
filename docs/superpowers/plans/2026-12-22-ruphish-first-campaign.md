# Ruphish: erste Kampagne — Implementierungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die intern abgenommene Ruphish-Instanz für die erste echte Kampagne „Urlaubsplanung 2027" produktiv schalten — öffentliche Landingpage `urlaub.kniff-agentur.de`, Mailer-Versand über mail04-Zugangsdaten, Inhalt und Empfängerliste (bis ca. 50) erst nach Nutzerfreigabe.

**Architecture:** Kein Source-Patch. Minimaler GitOps-Delta auf der bestehenden Instanz (App-Config, zweiter Service/Ingress, CNP-Egress, Gatus, ClusterIssuer-Zonenliste), DNS-Records auf dns01 (autoritativ, per SSH) und App-Daten (Domänen-Registrierung mit DNS-TXT- und HTTPS-Routing-Proof, Sending-Profile, Vorlage, Landingpage, Kampagne) über die authentifizierte Admin-API. Jede Aufgabe erzeugt Evidence unter `~/ruphish-evidence/20261222-campaign-setup/`.

**Tech Stack:** Kustomize/ArgoCD (Merge-Queue = Rollout), CiliumNetworkPolicy, cert-manager dns01/rfc2136, BIND auf dns01 (`88.198.107.13`), Ruphish-Admin-API (API-Key aus SOPS, nur im Prozess), Gatus.

**Spec:** `docs/superpowers/specs/2026-12-22-ruphish-first-campaign-design.md`

## Global Constraints

- GitOps: Alle Manifest-Änderungen per PR; `nix develop --command just validate` grün vor Push; Merge-Queue = Rollout (Recreate, kurze interne Unterbrechung akzeptiert).
- Live-Clusterzugriff nur read-only mit `KUBECONFIG=/tmp/opencode/kubeconfig-kellerio`. Genehmigte Mutationen außerhalb des Clusters: DNS-Edits auf dns01 per SSH, App-Daten über die Admin-API, Kampagnenstart nur nach ausdrücklichem Nutzer-GO. Keine mutierenden kubectl-Befehle.
- Keine SMTP-Zugangsdaten, Secrets oder Empfängerdaten im Repository, in Doku oder Chat; Zugangsdaten nur im Prozess (SOPS-Entschlüsselung oder lokale 0600-Datei), danach entfernt.
- Admin-UI `ruphish.jit.services` bleibt intern (Allowlist 192.168.0.0/16 + 100.64.0.0/10); nur der Phish-Listener wird öffentlich. Durch Vertrags-Test abgesichert (Review-Fokus 1).
- CNP-Egress bleibt minimal: kube-dns:53, DB:5432, mx02 `192.168.2.209:25` (plus Verifizierungs-Proof-Ziel, siehe Task 3). Kein Internet für die App.
- Feste Werte: Hostname `urlaub.kniff-agentur.de`; DNS `urlaub IN CNAME halbe.jit-creatives.de.`; ClusterIssuer-Zonenlisteneintrag `kniff-agentur.de` nur in `letsencrypt-prod` (rfc2136); Image-Pin unverändert (`git-9a7862819653-phase-60f0f8b61715@sha256:6f436987…`).
- App-API-Zugriff: API-Key `GOPHISH_INITIAL_ADMIN_API_TOKEN` aus `apps/base/ruphish/secret.sops.yaml` via `sops -d` nur im Prozess; Loopback-Port-Forward auf `svc/ruphish:3333`, danach schließen.
- Evidence: `~/ruphish-evidence/20261222-campaign-setup/` (secret-frei, Muster wie bisherige Acceptance-Belege).

## Review Focus

1. **Admin-UI versehentlich öffentlich** — Vertrags-Test in Task 2 assertet Allowlist-Annotation am Admin-Ingress und deren Abwesenheit am Phish-Ingress.
2. **TLS-Ausstellung schlägt fehl oder bleibt Pending** — Task 1 verifiziert die DNS-Records öffentlich, Task 2 prüft Certificate `Ready` und öffentlichen Abruf nach dem Rollout.
3. **Domänen-Verifizierung scheitert am NAT-Hairpin** — Task 3/4 erzwingen einen Verifizierungslauf mit klassifiziertem Fehlercode; Fallback Split-Resolution als eigener Config-Schritt mit eigenem kleinen PR.
4. **Mailer aktiv, aber Relay/Submission lehnt ab** — Task 5 macht Profil-Test-Versand vor jedem Kampagnenstart und prüft SPF/DKIM im empfangenen Header.
5. **Kampagne startet ohne Nutzer-GO oder Content-Review** — Task 6/7 haben explizite Nutzer-Gates als Schritt; ohne bestätigte Antwort kein Launch.

---

### Task 0: Branch und Prüfungsumgebung

**Files:** keine (Git-only).

- [ ] **Step 1: Branch von aktuellem `origin/main` anlegen** — im bestehenden Session-Worktree `git fetch origin main && git switch -c feat/ruphish-first-campaign origin/main`. Erwartung: Branch existiert, Arbeitsbaum sauber.
- [ ] **Step 2: Agent-Werkzeuge aktuell** — `nix develop --command just agents-check`. Erwartung: keine fehlenden/stale Dateien (bei Abweichung zuerst `just agents-setup` und neu starten).

### Task 1: DNS-Struktur auf dns01

**Files/Orte:** dns01 (`ssh root@88.198.107.13`), Zone `/etc/bind/dom/kniff-agentur.de.db` mit Includes (`.a` für Adressen, `.rr` für ACME- und weitere Records, Muster: `savar.de.rr`).

**Interfaces:**
- Produces: öffentlich auflösender Host `urlaub.kniff-agentur.de` (CNAME → `halbe.jit-creatives.de.`) und `_acme-challenge.urlaub`-Delegation in die dynamische Zone `dyn/acme.jit-creatives.de` — Voraussetzung für Zertifikat (Task 2) und Verifizierung (Task 3/4).

- [ ] **Step 1: Registry-Delegation belegen** — `dig +short NS kniff-agentur.de @1.1.1.1` → `ns.jit-creatives.de.` + `ns3.jit-creatives.de.`; Ausgabe als Evidence `dns-delegation.txt` sichern.
- [ ] **Step 2: Records eintragen** — auf dns01 in `/etc/bind/dom/kniff-agentur.de.a`: `urlaub IN CNAME halbe.jit-creatives.de.`; in `/etc/bind/dom/kniff-agentur.de.rr`: `_acme-challenge.urlaub IN CNAME _acme-challenge.urlaub.kniff-agentur.de.acme.jit-creatives.de.` (exakt das savar.de-Muster).
- [ ] **Step 3: Serial und Reload** — SOA-Serial in `kniff-agentur.de.db` um 1 erhöhen; `named-checkzone kniff-agentur.de /etc/bind/dom/kniff-agentur.de.db` → OK; `rndc reload kniff-agentur.de` → erfolgreich.
- [ ] **Step 4: Öffentliche Auflösung verifizieren** — `dig +short CNAME urlaub.kniff-agentur.de @1.1.1.1` → `halbe.jit-creatives.de.`; `dig +short A urlaub.kniff-agentur.de @1.1.1.1` → `87.191.135.42`; `dig +short CNAME _acme-challenge.urlaub.kniff-agentur.de @1.1.1.1` → `…acme.jit-creatives.de.`-Kette. Ausgaben als Evidence `dns-records.txt`.
- [ ] **Step 5: Commit-los dokumentieren** — Evidence-Dateien in `~/ruphish-evidence/20261222-campaign-setup/` ablegen (DNS liegt außerhalb des Repos; die Dokumentation erfolgt im Abschluss-PR Task 8).

### Task 2: Vertrags-Test und Manifest-PR (Rollout)

**Files:**
- Create: `scripts/ci/test_ruphish_public_contract.py`
- Create: `apps/base/ruphish/service-phish.yaml`, `apps/base/ruphish/ingress-phish.yaml`
- Modify: `apps/base/ruphish/configmap.yaml`, `apps/base/ruphish/deployment.yaml`, `apps/base/ruphish/network-policy.yaml`, `apps/base/ruphish/kustomization.yaml`, `apps/overlays/main/cluster-config.yaml`, `apps/base/gatus/values.yaml`, `infrastructure/base/cert-manager/cluster-issuer.sops.yaml`

**Interfaces:**
- Consumes: Task-1-DNS (CNAME/ACME-Delegation), bestehenden Ingress `apps/base/ruphish/ingress.yaml` als TLS/Annotations-Muster, Rendering-Muster aus `scripts/ci/test_ruphish_mcp_rbac.py`.
- Produces: laufender Phish-Listener `0.0.0.0:8081` hinter Service `ruphish-phish` und öffentlichem Ingress `urlaub.kniff-agentur.de` (TLS-Secret `ruphish-phish-tls`); aktiver Mailer-Worker; CNP-Egress `192.168.2.209:25`; Gatus-Endpoint.

- [ ] **Step 1: Vertrags-Test RED schreiben** — `scripts/ci/test_ruphish_public_contract.py` nach dem Muster von `test_ruphish_mcp_rbac.py` (Overlay mit synthetischen SOPS rendern). Asserts: (a) Configmap `phish_server.listen_url == "0.0.0.0:8081"`, (b) Deployment-Args enthalten nicht `--disable-mailer`, (c) `domain_verification.trusted_proxies` enthält `10.244.0.0/16`, (d) `admin.allowed_internal_hosts` enthält `192.168.2.209`, (e) Service `ruphish-phish` mit Port 8081 existiert, (f) Ingress `ruphish-phish` mit Host `urlaub.kniff-agentur.de`, **ohne** `nginx.org/whitelist-source-range`, **mit** `nginx.org/limit-rps`, (g) Admin-Ingress `ruphish` behält `nginx.org/whitelist-source-range` mit beiden Netzen (Regressionsschutz), (h) CNP-Egress-Regel zu `192.168.2.209:25`, Ingress-Regel für 8081 nur aus `ingress-nginx`, (i) Gatus-Endpoint `https://urlaub.kniff-agentur.de` vorhanden.
- [ ] **Step 2: Test ausführen — erwartet FAIL** — `nix develop --command env PYTHONDONTWRITEBYTECODE=1 python3 -m unittest scripts.ci.test_ruphish_public_contract` → FAIL mit den fehlenden Feldern.
- [ ] **Step 3: Manifeste implementieren** — Configmap: `listen_url` ändern, `domain_verification.trusted_proxies: ["10.244.0.0/16"]`, `admin.allowed_internal_hosts: ["192.168.2.209"]` ergänzen. Deployment: `--disable-mailer` entfernen, benannten Container-Port `phish 8081/TCP` ergänzen. `service-phish.yaml` (Selector wie bestehend, Port 8081 → targetPort `phish`). `ingress-phish.yaml` nach Muster `ingress.yaml` (Klasse, `cert-manager.io/cluster-issuer: letsencrypt-prod` entsprechend dem bestehenden Ingress), ohne Allowlist, mit `nginx.org/limit-rps: "10"` und `nginx.org/limit-connections: "20"`. CNP: Ingress 8081 von ingress-nginx, Egress `toCIDR: 192.168.2.209/32` auf Port 25. `cluster-config.yaml`: `host_ruphish_phish: urlaub.kniff-agentur.de`. Kustomization um beide neuen Dateien ergänzen. Gatus: Endpoint-Block (Gruppe `public`, Intervall wie Nachbarn).
- [ ] **Step 4: ClusterIssuer-Zonenliste** — `nix develop --command sops edit infrastructure/base/cert-manager/cluster-issuer.sops.yaml`: unter `letsencrypt-prod` im rfc2136-Solver `dnsZones` den Eintrag `- kniff-agentur.de` ergänzen (nur dort; Secret-Inhalt unverändert; danach `just secrets-check`).
- [ ] **Step 5: Test ausführen — erwartet PASS** — wie Step 2 → OK.
- [ ] **Step 6: Gesamtes Gate** — `nix develop --command just validate` → EXIT 0; gerendertes Ruphish-Overlay inspizieren: 15 Ressourcen (13 + Service + Ingress), neuer Digest unverändert, Mailer-Flag weg. Auszug als Evidence `render-contract.txt`.
- [ ] **Step 7: Commit, PR, Merge** — Commit `feat(ruphish): expose phish listener publicly and enable mailer`; PR erstellen; CI grün abwarten; per Merge-Queue mergen (= Rollout). Erwartung: ArgoCD Synced, neuer Pod 1/1 Ready, 0 Restarts.
- [ ] **Step 8: Post-Rollout read-only** — (a) Zertifikat: `kubectl get certificate -n ruphish` → `ruphish-phish-tls` Ready True (innerhalb weniger Minuten; sonst dns01-Solver-Logs lesen). (b) Loopback-Test: Port-Forward auf `svc/ruphish-phish:8081`, `curl -H "Host: urlaub.kniff-agentur.de" http://127.0.0.1:<port>/robots.txt` → `User-agent: * Disallow: /` mit `no-store`. (c) Öffentlicher Test von dns01: `curl -sSI https://urlaub.kniff-agentur.de/robots.txt` → HTTP 200, gültige Kette. (d) Gatus-Check grün; falls NAT-Hairpin den In-Cluster-Check bricht: Fallback-Konfiguration (interner Check oder `external-endpoints`) in einem Folge-PR. Evidence `post-rollout.txt`.

### Task 3: Domäne in der App registrieren (Challenge ziehen)

**Files/Orte:** App-API; Evidence-JSON.

**Interfaces:**
- Consumes: API-Key aus `secret.sops.yaml`; Route-Tabelle aus `crates/ruphish-http/src/server.rs` (Domänen-Ressource, authentifiziert).
- Produces: registrierte Domäne mit Challenge-Wert `ruphish-verification=<challenge>` und `txt_name` `_ruphish-verify.urlaub.kniff-agentur.de` (Input für Task 4).

- [ ] **Step 1: API-Key laden (nur im Prozess)** — `sops -d apps/base/ruphish/secret.sops.yaml` in eine Variable/Temp-Datei 0600 außerhalb des Repos; danach entfernen.
- [ ] **Step 2: Domäne registrieren** — Loopback-Port-Forward auf `svc/ruphish:3333`; `POST /api/domains` (exakte Route aus `server.rs`) mit `hostname: urlaub.kniff-agentur.de` bzw. dem dort definierten Feldnamen. Antwort enthält `txt_name`/`txt_value`/Challenge. Response **ohne** Zugangsdaten als Evidence `domain-registration.json`.

### Task 4: Verifizierungstext und eligible Domäne

**Files/Orte:** dns01 (TXT), App-API (Verifizierungslauf), optional Folge-PR (Split-Resolution).

**Interfaces:**
- Consumes: Challenge aus Task 3; DNS-Mechanik aus Task 1.
- Produces: `eligible` Domäne — Voraussetzung für Kampagnen (Task 7).

- [ ] **Step 1: TXT-Record setzen** — auf dns01 in `kniff-agentur.de.rr`: `_ruphish-verify.urlaub IN TXT "ruphish-verification=<challenge>"` (Wert aus Task 3); Serial-Bump, `named-checkzone`, `rndc reload`; öffentliche Verifizierung mit `dig +short TXT _ruphish-verify.urlaub.kniff-agentur.de @1.1.1.1`.
- [ ] **Step 2: Verifizierungslauf starten** — App-API (Domänen-Ressource): Verifizierung/Check auslösen; Status abfragen. Mögliche Ergebnisse: `verified/eligible` → weiter zu Step 4. Fehlercode `domain_https_unavailable`/`domain_routing_mismatch` → der HTTPS-Proof des Pods scheitert am NAT-Hairpin (öffentliche Route ist per Task 2 Step 8c von außen belegt) → Step 3.
- [ ] **Step 3 (bedingt): Split-Resolution** — falls der HTTPS-Proof am NAT-Hairpin scheitert: kleinem Folge-PR `domain_verification.resolvers` auf einen internen Resolver setzen, der `urlaub.kniff-agentur.de` intern auflöst, plus `allowed_networks: ["192.168.2.246/32"]` (und CNP bleibt wie ist, da Ziel intern über kube-dns läuft); Rollout; Verifizierungslauf wiederholen. Erwartung: `eligible`.
- [ ] **Step 4: Eligible belegen** — Domänen-Status (ohne Challenge-Wert) als Evidence `domain-verified.json`; Commit-los.

### Task 5: SMTP-Konto, Sending-Profile, Probe-Versand

**Files/Orte:** App-API; mail04-Zugangsdaten vom Nutzer; Evidence.

**Interfaces:**
- Consumes: Nutzer-Input (Submission-Endpoint host/port, Benutzer, Passwort; erwartbar mail04, Submission-Port 587); `admin.allowed_internal_hosts` aus Task 2 (falls der Endpoint eine andere interne IP als `192.168.2.209` hat: in diesem Task zuerst die IP in einem Mini-PR ergänzen).
- Produces: getestetes Sending-Profile `urlaub-2027` (Name frei wählbar, einheitlich verwenden).

- [ ] **Step 1: Nutzer-Input einsammeln** — Host/Port/Benutzer/Passwort erfragen; nur im Prozess bzw. 0600-Datei außerhalb des Repos halten. IP des Hosts prüfen; falls nicht `192.168.2.209`: `allowed_internal_hosts`-Ergänzung als Mini-PR + Rollout vor dem Profiltest.
- [ ] **Step 2: Sending-Profile anlegen** — per App-API: Name `urlaub-2027`, Host/Port/Benutzer/Passwort, TLS wie von der App unterstützt (`smtp/authentication.rs`); Response ohne Passwort als Evidence `smtp-profile.json`.
- [ ] **Step 3: Profil-Test-Versand** — Testsendung der App (Profil-Test-Funktion, `profile_diagnostics`) an ein Postfach des Nutzers. Im empfangenen Mail prüfen: SPF-Status (`Received-SPF: pass` bzw. AUTH-Ergebnis), DKIM-Signatur/Selector `2023`, From-`kniff-agentur.de`, Link auf `https://urlaub.kniff-agentur.de/…`. Kopfzeilen (ohne Credentials) als Evidence `probe-mail-headers.txt`.
- [ ] **Step 4: Klick-Test über öffentlichen Pfad** — Link aus der Testmail im Browser des Nutzers oder per curl (GET) öffnen; in der App prüfen, dass das Klick-Event erfasst wurde (Event-Count). Evidence `probe-click.json`.

### Task 6: Vorlage und Landingpage (Vorschlag) mit Nutzer-Review

**Files/Orte:** App-API; Evidence.

**Interfaces:**
- Consumes: Sending-Profile `urlaub-2027` (Task 5), Domäne (Task 4).
- Produces: Vorlage `Urlaubsplanung 2027` und Landingpage, beide per Nutzer-Review bestätigt.

- [ ] **Step 1: Landingpage anlegen** — per App-API: Titel `Urlaubsplanung 2027`, neutrale Informationsseite ohne Formular/Credential-Capture, Tracking-Klick zählt. Vorschlagstext: kurze Info „Urlaubsplanung 2027 – Anmeldung“ mit Hinweischarakter.
- [ ] **Step 2: Vorlage anlegen** — per App-API: deutsch, HR-Stil, Absender `personal@kniff-agentur.de` (finaler Absender vom Nutzer bestätigen), Betreff „Urlaubsplanung 2027 – Bitte kurz prüfen“, Körper mit personalisiertem Anrede-Platzhalter und Link-Platzhalter auf die Landingpage; Öffnungs-Tracking an, Klick-Tracking an (Trackings wie im Design besprochen: still, kein Hinweis-Interstitial in Vorschlag — Nutzer-Review entscheidet).
- [ ] **Step 3: Nutzer-Review-Gate** — Vorschau/Vorschau-Versand an Nutzerpostfach; Nutzer bestätigt oder korrigiert (kein Weiterkommen ohne Bestätigung). Bestätigung mit Datum als Evidence `content-review.txt`.

### Task 7: Kampagne anlegen, Empfänger importieren, Start mit Nutzer-GO

**Files/Orte:** App-API; Evidence; Monitoring.

**Interfaces:**
- Consumes: Domäne eligible (Task 4), Sending-Profile (Task 5), Vorlage/Landingpage (Task 6), Empfängerliste vom Nutzer (bis ca. 50).

- [ ] **Step 1: Gruppe und Empfänger anlegen** — per App-API: Gruppe `urlaub-2027`; Empfängerliste des Nutzers importieren (CSV/API-Felder Firstname/Lastname/Email); Anzahl gegen Erwartung (≤ 50) prüfen; keine Adressen in Evidence/Logs.
- [ ] **Step 2: Kampagne anlegen (Entwurf)** — per App-API: Kampagne `Urlaubsplanung 2027`, Gruppe, Vorlage, Landingpage, Sending-Profile, Domäne `urlaub.kniff-agentur.de`; Launch-URL aus der registrierten Domäne. Status: Entwurf, **nicht gestartet**.
- [ ] **Step 3: Nutzer-GO-Gate** — dem Nutzer Zusammenfassung (Kampagnenkonfiguration, Empfängeranzahl, Startzeitpunkt) präsentieren; ausdrückliches GO einholen (kein Start ohne).
- [ ] **Step 4: Start und Versand-Beobachtung** — Kampagne per API starten (oder Nutzer startet in der UI); während des Versandfensters beobachten: Event-Counts steigen, keine Fehler-Events, Readiness-Phasen (`storage_phase`) im Log, Gatus-Check grün. Bei `storage_timeout`-Stalls: klassifizieren und als Beobachtung dokumentieren (kein Abbruch bei Selbstheilung). Evidence `campaign-launch.json`, `send-window-observation.txt`.
- [ ] **Step 5: Ergebnis sichern** — nach Versandende: Event-/Klick-Zahlen, Kampagnenstatus; Report-Export (CSV) für den Nutzer. Evidence `campaign-result.json`.

### Task 8: Doku, Spiegel, Teardown-Erinnerung

**Files:**
- Modify: `docs/runbooks/ruphish-cluster-acceptance.md` (neuer Abschnitt „Erste Kampagne“), `docs/PRODUCTION-READINESS.md` (Timeline-Eintrag), dieser Plan (Status)
- Mirror: `root@192.168.23.19:/root/ansible/kellerio-docs/`

- [ ] **Step 1: Runbook und Readiness aktualisieren** — Konfiguration, DNS-Records, Verifizierungsnachweis, Kampagnenlauf, Beobachtungen (inkl. `storage_timeout`-Fenster während des Versands) dokumentieren; offene Punkte (DKIM-Verifikation dauerhaft, Abbau) benennen.
- [ ] **Step 2: Docs-PR** — Branch `docs/ruphish-first-campaign` von `origin/main`, Commit, PR, CI grün, Merge. Danach Docs-Spiegel mit SHA256-Verifikation (Runbook + Readiness) wie etabliert.
- [ ] **Step 3: Teardown-Erinnerung einplanen** — Automation (4 Wochen nach Kampagnenende): Ingress `ruphish-phish`, Service, Gatus-Endpoint, `_ruphish-verify`-TXT und `urlaub`-CNAME entfernen; DNS-Serial-Bump; Nutzer vor Ausführung informieren.
