# Host-spezifische Temp-Verzeichnisse in CI-Skripten (21.12.2026)

Das Ruphish-Build-Skript legte sein Arbeitsverzeichnis hartkodiert unter
`/tmp/opencode/ruphish-build.*` an — ein auf dem lokalen Host vorgeschaffenes
Verzeichnis. Der neue Runner-Regressionstest lief lokal grün, im CI-`validate`
Job schlug `mktemp` mit `No such file or directory` fehl, weil GitHub-Runner
dieses Verzeichnis nicht haben. Der fehlerhafte Exit kam erst nach dem
Nix-Setup, also sah es aus wie eine flaky Infrastruktur; es war ein
Portability-Defekt im eigenen Code.

Regel: Skripte unter `scripts/` laufen auch in Pull-Request-CI auf fremden
Runnern und dürfen keine host-spezifischen Pfade voraussetzen. Temp-Orte
kommen aus `${TMPDIR:-/tmp}`; host-bezogene Standorte (größere tmpfs,
zugelassene Verzeichnisse) gehören in die Aufrufer-Umgebung, nicht in das
Skript. Lokale Abweichungen bleiben möglich, indem der Operator `TMPDIR`
setzt.

Der Checkable-Pattern-Begleiter steht in `scripts/ci/guardrails.sh`
(Abschnitt "Shared scripts must not hardcode host-specific temp dirs") und
verhindert `mktemp`-Templates mit `/tmp/opencode`, `/home/` oder `/Users/`
unter `scripts/`. Das lokal nur genutzte Pilot-Harness
(`images/ruphish/pilot_contract.py`) bleibt davon ausgenommen: Es läuft
ausschließlich auf dem Abnahmerechner, und sein Temp-Ort ist dort bewusst
gewählt.
