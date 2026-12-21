# RuPhish: getrennte Pool-/SQL-Diagnostik

## Freigabe und Ziel

Am 21.12.2026 hat Ingo das Kurzdesign ausdrücklich freigegeben:
fehlgeschlagene Readiness-Prüfungen im tatsächlichen App-Pool nach
Pool-Akquise und SQL-Ausführung unterscheiden, ohne Sicherheits- oder
Timeout-Grenzen zu ändern. Umsetzung und PR vorbereiten; kein vorzeitiger
Rollout und keine Produktions-/Versandfreigabe.

Die aktuelle Diagnose meldet wiederholt `storage_timeout` nach 1.000 ms.
Der Read-only-Kontrolllauf vom 21.12. lieferte acht Settings-Abfragen mit
0,886–1,262 ms, keine beobachteten Settings-Locks und null Deadlocks.
Das ist kein zeitlich korrelierter Gegenbeweis gegen sporadische DB-Probleme.
Beleg: `~/ruphish-evidence/20261221T061524Z-readonly-db-diagnosis.json`.

## Ansätze

1. **Externe Read-only-DB-Messung:** zuerst gewählt und durchgeführt; ohne
   neues Image möglich, misst jedoch weder den SQLx-Pool noch dessen
   Akquise-/Verbindungsprüfung.
2. **Phasenmessung im bestehenden Diagnose-Patch:** jetzt gewählt, weil
   nur dort die fehlschlagende Probe selbst beobachtet wird. Kosten:
   neuer Quellbuild, alle Gates, zwei vollständige Piloten, PR/Review.

Mehr externe SELECTs allein ersetzen keine Pool-Messung. Eine Erhöhung der
Deadline ohne belegte Ursache ist keine Alternative.

## Vertrag

- Basis bleibt Source `9a78628196533f7e09301a16f8133f4e9b73b3ca` mit den
  bestehenden sechs SHA256-gepinnten Abweichungen; neuer Patch `0007`.
- Timeout bleibt **eine Sekunde einschließlich Pool-Akquise**.
- Unverändert: ein nicht wartender Semaphore-Permit, Schema-Prüfquery,
  ursprünglicher Pool, fehlgeschlagene Schema-Prüfung fail-closed,
  irreversible Drain-Semantik und Freigabe des Permits nach Abbruch.
- Nur PostgreSQL-Akquise und anschließende SQL-Abfrage separat messen.
  Akquise umfasst ausdrücklich auch SQLx-Ping und Verbindungsaufbau;
  diese Unterphasen werden mit diesem Patch noch nicht unterschieden.
- Bei Fehlern ausschließlich feste Phasennamen, monotone Dauern sowie
  aktuelle Poolgröße und Idle-Zahl protokollieren. Poolzustand ist eine
  Momentaufnahme, kein Beweis für einen belegten oder freien Permit.
- Keine Credentials, DSNs, SQL-Fehlertexte, Querytexte oder Empfängerdaten.
  Erfolgreiche Probes und Liveness erzeugen weiterhin keine Diagnose-Logs.
- HTTP-Status, JSON, Header, Startup-/Overlap-/Drain-Grundcodes bleiben
  unverändert. SQLite/MySQL und bestehende Storage-Fakes bleiben kompatibel.
- Keine neuen Dependencies, Lockfile-Updates, Advisory-Ausnahmen,
  aktiven Readiness-Poller oder Änderungen an Ressourcen/Netzregeln.

## Abnahme und Grenzen

Tests müssen Akquise-Timeout, SQL-Timeout, erfolgreichen Stufenwechsel,
Abbruch/Permit-Freigabe, Overlap, Drain und die Log-Feld-Allowlist abdecken.
Vor einem Imagewechsel: frische Cargo-/beide npm-/Runtime-Gates, vollständige
Rust-/UI-Tests, zwei PostgreSQL-Piloten inklusive Browser, Provenienz und
Digestvergleich, gerenderter Manifestvertrag, `just validate` und Review.

Auch ein erfolgreicher Diagnose-Rollout schließt die Readiness-Abnahme nicht.
Danach erst Fehlerphase im echten Fehlerfenster auswerten. Switchover,
Hubble-Nachweis und separate Versand-/Empfängerfreigaben bleiben eigenständig.

## Build-Voraussetzung

Lokal waren am 21.12. nur 3,8 GiB frei: kein vollständiger Neubau dort.
Der bereits freigegebene alternative Buildhost `hcf.zeuthen.desy.de`
war beim SSH-Preflight nicht erreichbar. Vor Buildstart Erreichbarkeit
und ausreichend persistenten Speicher bestätigen; keine fremden
Container/Images löschen und kein globales Prune verwenden.

## Zusätzliche Freigabe: Runtime-Sicherheitskorrektur

Der erste Vollbuild bestand Quellgates und Tests, scheiterte jedoch am
Runtime-HIGH CVE-2026-136270. Ingo genehmigte am 21.12. ausdrücklich
`glibc-2.44`, `glibc-2.44-locale-posix`, `ld-linux-2.44` und
`libcrypt1-2.44` jeweils exakt `2.44-r34` statt `2.44-r31`.
Keine anderen Dependency-Bumps und keine Advisory-Ausnahme. Tatsächliches
Paketdelta muss sich auf diese vier Versionen begrenzen. Unveränderte
Quell-/Testlayer dürfen identitätsgebunden wiederverwendet werden;
Runtime-Gate und beide vollständigen Piloten sind erneut erforderlich.
