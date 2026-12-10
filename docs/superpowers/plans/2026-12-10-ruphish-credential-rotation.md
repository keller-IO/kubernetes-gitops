# Ruphish Credential Rotation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Alle exponierten Zugänge ersetzen und ihre Ungültigkeit nachweisen.

**Architecture:** Gestaffelter Cutover über Credential-Authority und SOPS/GitOps, nur bestätigte Registry-Mitnutzer. Aktive App-Credentials werden unabhängig vom Bootstrap-Secret erneuert.

**Tech Stack:** GitLab registry auth, Garage, SOPS/age, CNPG, GitOps, Ruphish API/Chrome.

**Spec:** [Incident-Entwurf](../specs/2026-12-10-ruphish-prod-abnahme-design.md).

## Global Constraints

- Incident `ruphish-prod-abnahme`; Mailer bleibt deaktiviert.
- Kein Secret-Wert in Ausgabe, Argumenten, Report oder Git; kein raw KSOPS-Render.
- Nur bestätigte Mitnutzer ändern; keine Löschung vorhandener Backups.
- Erst neue Credentials beweisen, dann alte widerrufen; kein Rollback auf alte.
- Browser-Logins/2FA und Passwortwahl führt der Nutzer aus.

## Review Focus

- Secret-Vergleich/HTTP-Fehler dürfen keine Werte oder Account-Responses ausgeben.
- Ein cached Image-Pull darf eine falsche Registry-Berechtigung nicht verdecken.
- CNPG muss neue S3-Credentials tatsächlich nutzen, nicht nur das Secret sehen.
- Geändertes Bootstrap-YAML darf nicht als Rotation aktiver Zugänge gelten.
- Nicht erreichbare Authorities/extern unbekannte Mitnutzer müssen den passenden Teil blockieren.

### Task 1: Registry-Cutover mit bestätigtem Umfang

**Files:** Modify nur nachgewiesen betroffene `registry-pull.sops.yaml` bzw.
Registry-Dokumente in `expense-tracker/secret.sops.yaml`,
`jitmgmt/secret.sops.yaml`, `jitmgmt-staging/secret.sops.yaml`;
Modify `docs/runbooks/ruphish-cluster-acceptance.md`,
`docs/PRODUCTION-READINESS.md`.

**Interfaces:** Consumes die sechs Kandidaten aus dem Entwurf; produces
verschlüsselte neue Registry-Auth und ein Secret-freies Consumer-/Negativtest-Protokoll.

- [ ] Im Prozess nur die Registry-Auth-Tupel der sechs SOPS-Dokumente
  vergleichen; ausschließlich Dateipfad/Namespace und Match ausgeben.
  Test: nicht passende Secrets erscheinen nicht in der Änderungsliste.
- [ ] Bei `gitlab.jit-creatives.de` Token-Typ, Eigentümer, Scopes und bekannte
  externe Nutzer prüfen; fehlende Berechtigung als Blocker melden, nicht
  durch Admin-Konsole/ungeprüfte Credentials umgehen.
- [ ] Vor Cutover aktuellen Manifestzugriff pro betroffenem gepinnten Image
  erfassen. Dateninhalt nicht drucken; nur HTTP-Ergebnis und Digest.
- [ ] Ersatz-Credentials mit minimalem Registry-Lesezugriff ausstellen und
  ohne Log-Ausgabe in SOPS übernehmen. Wenn die Authority nur interaktive
  Ausgabe zulässt, sichere Übergabe an den Nutzer statt Snapshot des Tokens.
- [ ] Positivtest der neuen Auth an **allen** betroffenen Manifest-Digests
  ohne lokalen Image-Cache; fehlende Berechtigung muss fehlschlagen.
- [ ] `nix develop --command just validate`, unabhängiges Review, PR/CI/Merge;
  Argo-Sync der tatsächlichen Consumers bestätigen.
- [ ] Alten Token bei der Authority widerrufen. Dieselben alten Credentials
  müssen am Token-/Manifestzugriff 401/403 liefern; neue bleiben erfolgreich.
  Bekannte externe Consumers müssen vorher bestätigt umgestellt sein.
- [ ] Nur Test-Authdateien entfernen; Secret-freie Ergebnisse mit UTC/Consumer-
  Namen dokumentieren und Änderungen committen. Kein Erfolg bei offenem Widerruf.

### Task 2: Garage-Key und Backup-Cutover

**Files:** Modify `apps/base/ruphish/backup-s3.sops.yaml`,
`docs/runbooks/backup-restore.md`, Cluster-Runbook und Readiness.

**Interfaces:** Consumes Bucket `backup-ruphish`; produces ausschließlich
neuen produktiven RW-Key und einen erfolgreichen frischen Primary-Backup-Nachweis.

- [ ] Eingesetzte CNPG-Version/Reload-Verhalten vor Cutover aus Source/Docs
  verifizieren; Secret-Update allein ist kein Nutzungsnachweis.
- [ ] Neuen eindeutig benannten Key `backup-ruphish-20261210` erstellen,
  nur read/write auf `backup-ruphish`, kein owner. Secret-Ausgabe direkt
  verarbeiten/verschlüsseln, niemals an Tool-stdout.
- [ ] Testmarke in eigenem Bucket PUT/GET/DELETE erfolgreich; Fremdbucket
  `backups` mit neuem Key 403. Keine vorhandenen Objekte verändern.
- [ ] Neues SOPS-Secret validieren, reviewen, per PR ausrollen.
- [ ] Fortlaufende WAL-Archivierung mit neuer Auth und ein explizit
  benanntes Primary-Backup `ruphish-pg-prod-abnahme-20261210` nachweisen.
  Vor Erstellung bei Namenskollision anhalten; nichts Vorhandenes ersetzen.
- [ ] Erst dann alten Key entziehen/löschen; vorherigen S3-GET/LIST mit
  alten Credentials negativ prüfen, neue Archivierung danach erneut beweisen.
- [ ] Backup-ID, End-WAL und dessen Archive-Log als Interface für Restore
  vormerken. Dieses S3-Cutover-Backup ersetzt nicht das nach Task 3
  zwingend neu zu erstellende Restore-Backup. Keine Bucket-/Backup-Löschung.

### Task 3: Aktive App-Zugänge und Bootstrap

**Files:** Modify `apps/base/ruphish/secret.sops.yaml`; Cluster-Runbook und Readiness.

**Interfaces:** Consumes bestehender Admin und Browser-Handoff; produces
nachweislich ungültige exponierte Zugänge und sichere neue Bootstrap-Werte.

- [ ] Nutzer ändert das aktive Passwort über My account; keine Passwortwahl
  oder Login-Automation im echten Browser. Erfolgreicher neuer Login und
  Ablehnung des exponierten Bootstrap-Passworts werden vom Nutzer bestätigt.
- [ ] Aktiven API-Key getrennt rotieren. Gepinnte API: `POST /api/reset`,
  leeres URL-encoded Formular mit Bearer-Auth; Response `data` ist geheim.
  Neue Daten nur in geschützte Verarbeitung/Speicherung, nie als Tool-Resultat.
- [ ] Nichtmutierenden API-GET mit altem Key ablehnen, mit neuem Key
  erfolgreich ausführen. Account-GETs enthalten `api_key`: nicht protokollieren.
- [ ] Neue Bootstrap-Werte verschlüsseln; aktive API-Key-Rotation nicht
  durch bloßen Austausch der Env-Quelle ersetzen.
- [ ] Kontrollierten App-Rollout nur nach Validate/Review/PR; erneut prüfen,
  dass alte Zugänge nicht reaktiviert werden. Kampagne 1/Klick 2 erhalten.
- [ ] Nach sämtlichen aktiven Rotationen und Restart-Negativtests ein
  weiteres eindeutig benanntes Primary-Backup erstellen. Bei Kollision
  nichts ersetzen. Dessen Abschluss und archiviertes End-WAL bilden das
  verbindliche Restore-Interface; Erstellungszeit muss nach den Tests liegen.
- [ ] Erst wenn alle drei Tasks einschließlich Negativtests bestehen:
  Punkt 1 als PASS markieren und Dokumentation zum Doku-Host kopieren.
