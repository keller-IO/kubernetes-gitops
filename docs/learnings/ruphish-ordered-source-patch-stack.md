# RuPhish: Folgepatches brauchen einen geordneten Preflight

## Beobachtung am 21.12.2026

`python3 images/ruphish/source_patches.py <source> images/ruphish`
scheiterte beim neuen Phasenpatch `0007`: dessen Kontext verwendete die
mit `0004` hinzugefügten Readiness-Felder. Einzeltests des neuen Codes
bestanden, aber der vollständige Quell-Replay nicht.

## Ursache

Der bisherige Applier übergab alle Patches gemeinsam an
`git apply --check <alle-patches>` und danach an einen gemeinsamen
Apply-Aufruf. Die aufeinander aufbauenden Änderungen derselben Health-Dateien
ließen sich so nicht prüfen. Dass die bisherigen Lockfile-Patches gemeinsam
funktionierten, belegte keine Unterstützung für beliebige geordnete Stacks.

## Korrektur

Alle Manifestpfade und SHA256 zuerst unverändert prüfen. Die komplette
Patchfolge dann **nacheinander in einer isolierten Sourcekopie** anwenden.
Erst nach erfolgreichem vollständigem Preflight die echte Buildquelle
in derselben Reihenfolge ändern. Die Trial-Kopie erhält keine Git-Metadaten,
Compiler-Zwischenprodukte oder `node_modules`; Symlinks bleiben Symlinks.
Es ist keine Release-Ausnahme und keine Änderung an den genehmigten
Patchinhalten oder deren Identitäten.

Die Quellen sollen dabei frisch und allein durch den Buildprozess verwaltet
sein: der Preflight ist kein Schutz gegen gleichzeitige fremde Änderungen
während des anschließenden echten Apply.

## Automatische Prävention

Die vorhandene Ruphish-Testsuite in `just test` prüft jetzt:

- `test_ordered_overlapping_patches_apply_in_manifest_order`: echter
  zweistufiger Patch mit abhängigem Kontext erzeugt das erwartete Ergebnis.
- `test_later_patch_preflight_failure_preserves_entire_source`: ein später
  inapplicabler Patch verändert die Originalquelle auch nicht teilweise.
- Bestehende SHA256-/Pfad-/Manipulationsprüfungen bleiben wirksam.

Zusätzlich alle sieben realen Patches auf dem exakten Upstream reproduziert
und Health-Dateien sowie Manifeste/Lockfiles bytegenau mit dem getesteten
Stand verglichen. Ein Source-Replay ersetzt weiterhin keinen vollständigen
Quellbuild, Audit oder PostgreSQL-/Browser-Pilot.
