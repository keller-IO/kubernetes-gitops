# Ruphish Browser-E2E im lokalen Pilot

**Status:** freigegeben und umgesetzt am 06.12.2026; zwei Pilotläufe 10/10.
Abweichung vom Plan: Der Browser teilt zusätzlich den User-Namespace der App
(UID 10001), weil ein eigener nicht dem Netz-Namespace beitreten kann.

**Ziel:** Echter Browser gegen das bereits abgenommene lokale Artefakt:
Bootstrap-Login und erzwungener Passwortwechsel über die UI sowie Anlage
einer vollständigen synthetischen Kampagne ausschließlich über die UI.
Prüft zusätzlich, was curl nicht sieht: WASM-Start, CSP, Client-Routing,
Formular-CSRF im Browser.

**Grundlage:** Image `sha256:18126f69…` aus `~/ruphish-evidence/20261206-build2`,
Quelle `9a786281…`. Keine Änderung an Build, Patches oder Runtime-Image.

## Rahmen (unverändert aus dem Pilot)

- Keine Hostports, kein Internet zur Laufzeit, keine Registry, kein Cluster,
  keine echten Empfänger, Mailer aus, Öffnungstracking aus.
- Nur gelabelte eigene Laufressourcen; kein Prune.
- Geheimnisse nur als 0600-Dateien, nie in argv, Logs, Reports oder Screenshots.

## Werkzeug

- Upstream-Werkzeug wiederverwenden: `assets/website-demo` pinnt
  Playwright 1.64.1 mit Lockfile (`playwright`, `playwright-core`, sonst nichts).
- Offizielles Image `mcr.microsoft.com/playwright:v1.64.1-noble@sha256:2f05f8a734509a7b3f26a912639488ee08f58a7b292d14d62271bcff9038768f`
  (aufgelöst 06.12.2026) in `inputs.json` pinnen.
- Neues Rezept `just ruphish-browser-tools OUTPUT`: holt die gepinnte Quelle,
  baut `localhost/ruphish-pilot-browser:run-<uuid>` aus Image-Digest plus
  `npm ci --ignore-scripts` mit dem Upstream-Lockfile, führt `npm audit --json`
  aus und schreibt `browser-tools.json` (Image-ID, Lockfile-SHA256, Audit).
  HIGH/CRITICAL im npm-Audit blockiert wie bei den anderen Gates.
- **Entscheidung nötig:** Trivy des Playwright-Images (Ubuntu + Browser) wird
  voraussichtlich viele OS-Befunde haben. Vorschlag: Bericht erfassen und im
  Runbook ausweisen, aber **nicht** gaten, weil das Image nur Testwerkzeug ist,
  nie ausgeliefert wird und nur im isolierten Netz mit Wegwerfdaten läuft.

## Ausführung

- Pilot erhält ein drittes Pflichtargument:
  `just ruphish-pilot OUTPUT ARTIFACT_JSON BROWSER_TOOLS_JSON`.
  Fehlende/ungeprüfte Browser-Belege → Abbruch vor Containerstart.
- Neuer zehnter Pflichtfall `test_browser_admin_ui_flow`. Er läuft gegen
  eine **eigene frische Datenbank und App-Instanz** im selben Lauf, damit die
  bestehenden API-Fälle (Bootstrap-Zustand, Passwortwechsel-Pflicht) unverändert
  bleiben.
- Browser-Container: `--network container:<app>` (gleicher Netz-Namespace wie
  das curl-Harness, also keine Default-Route, bereits geprüft), Nicht-Root,
  read-only Rootfs, `cap-drop=ALL`, `no-new-privileges`, `/tmp` als tmpfs,
  Speicherlimit 2 GiB. Chromium headless, Locale `en-US`, UTC.
  Skript liegt im Repo (`images/ruphish/browser_flow.mjs`), wird read-only
  eingebunden.

## Fallablauf `test_browser_admin_ui_flow`

1. `/login` öffnen; WASM-App muss rendern (Heading sichtbar).
2. Bootstrap-Zugang über das echte Formular; Erwartung: Umleitung auf
   Passwortwechsel. Direkter Aufruf von `/campaigns` muss weiter dorthin führen.
3. Neues Passwort über die UI setzen; danach Dashboard sichtbar.
4. Über die UI anlegen: Domain (`http://127.0.0.1:8081`), Gruppe mit
   `synthetic@example.test`, Template, formularfreie Seite, deaktiviertes
   Versandprofil (`127.0.0.1:9`), Kampagne mit Öffnungstracking aus.
5. Harness prüft unabhängig per API/DB: alle Objekte mit erwarteten Werten,
   Kampagne `mailer_enabled=false`, `track_opens=false`, keine Versandereignisse.
6. Über den gesamten Ablauf: keine `pageerror`, keine Console-Errors, keine
   CSP-Verletzung (`securitypolicyviolation`), keine fehlgeschlagenen
   Requests, kein HTTP ≥ 400 außer ausdrücklich erwarteten.
7. Neuer Browser-Kontext: Login mit neuem Passwort funktioniert, mit
   Bootstrap-Passwort nicht.

Selektoren über Rollen/Labels (`getByRole`, `getByLabel`), nicht CSS-Klassen.
Bei Fehler: Screenshot mit maskierten Passwortfeldern und gekürzter
Seitentext in `failure.json`; nur synthetische Daten.

## Tests zuerst (schnell, ohne Container)

- `REQUIRED_TESTS` enthält den Browserfall; fehlend/übersprungen = nicht bestanden.
- Fehlende, fremde oder gate-lose `browser-tools.json` wird abgewiesen.
- Browser-Skript-Ergebnis mit `pageerror`/CSP-Verletzung/Request-Fehler
  wird als Fehlschlag gewertet (Parser des Skript-Reports, nicht Exitcode allein).
- Browser-Container-Argumente: kein `--publish`, `--network container:`,
  read-only, cap-drop.

## Abnahme

- Zwei vollständige Läufe 10/10, Belege unter `~/ruphish-evidence/`.
- `just validate`, Runbook/Readiness/Learning aktualisieren, Commit auf
  `feat/ruphish-pilot`, kein Push.

## Risiken

- UI-Selektoren sind upstream nicht als stabiler Vertrag markiert; beim
  Versionswechsel ist der Fall nachzuziehen.
- Kampagnenanlage über die UI ist der aufwendigste Teil; falls ein Schritt
  ohne Upstream-Änderung nicht bedienbar ist, wird das gemeldet statt per
  API umgangen.
- Playwright-Image ca. 2 GB zusätzlich auf `/` (aktuell 19 GiB frei).
