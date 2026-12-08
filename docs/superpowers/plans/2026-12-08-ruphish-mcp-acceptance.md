# Ruphish MCP Acceptance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** CNPG-, Policy- und Service-Abnahme über MCP ermöglichen, ohne dessen Schreib- oder clusterweite Rechte zu erweitern.

**Architecture:** Namespaced Role und RoleBinding im Ruphish-App-Overlay. Bestehende MCP-ClusterRole bleibt unverändert.

**Tech Stack:** Kubernetes RBAC v1, Kustomize, Python unittest/PyYAML, Nix/just, ArgoCD.

**Spec:** [Freigegebener Entwurf](../specs/2026-12-08-ruphish-mcp-acceptance-design.md).

## Global Constraints

- Namespace `ruphish`; Subject `kubernetes-mcp/kubernetes-mcp-sa`.
- Ausschließlich `get`, `list`, `watch`; Ressourcen exakt wie im Entwurf.
- Keine Secrets, Wildcards, Proxy-/Exec-Zugriffe oder neuen ClusterRoleBindings.
- Keine direkten Clusteränderungen; keine entschlüsselten Renderausgaben.
- Nutzeränderung am alten Rolloutplan bleibt im bisherigen Worktree erhalten.

## Review Focus

- Namespace-Transformer darf den fremden ServiceAccount-Subject nicht umschreiben.
- Binding muss genau die neue namespaced Role referenzieren.
- Neue Berechtigungen dürfen nicht durch einen ClusterRoleBinding global werden.
- Zusätzliche Ressourcen, Verben und Wildcards müssen die Regressionstests brechen.
- Overlay muss Role und Binding tatsächlich rendern, ohne echte Secrets zu benötigen.

## Task 1: Namespace-begrenzte Diagnoseberechtigungen

**Files:**
- Create: `apps/base/ruphish/mcp-reader.yaml`
- Modify: `apps/base/ruphish/kustomization.yaml`
- Create: `scripts/ci/test_ruphish_mcp_rbac.py`
- Modify: `docs/PRODUCTION-READINESS.md`
- Create: `docs/runbooks/ruphish-cluster-acceptance.md`

**Interfaces:**
- Consumes: bestehendes App-Overlay, MCP-ServiceAccount, `just validate`.
- Produces: Role/RoleBinding `ruphish-mcp-reader`, ausführbare Regressionstests
  und ein Abnahmeprotokoll mit ausdrücklich offenen Betriebsschritten.

- [x] Baseline: `nix develop --command python3 -m unittest discover -s scripts/ci -p 'test_*.py'`: 22 Tests bestanden.
- [x] Failing Tests für exakte Role-Regeln, Subject/roleRef, Namespace,
  fehlende globale Bindings und tatsächlich gerenderte Einbindung schreiben.
  Dafür eine temporäre Kopie des App-Baums ohne KSOPS-Generator verwenden;
  keine echten Secrets entschlüsseln.
- [x] `nix develop --command python3 -m unittest discover -s scripts/ci -p 'test_ruphish_mcp_rbac.py'`:
  zunächst FAIL wegen fehlender Role.
- [x] Role und RoleBinding nach Entwurf ergänzen und in Kustomization aufnehmen.
- [x] Dieselben Tests erneut ausführen: PASS, einschließlich gerendertem
  Namespace `ruphish` und unverändertem Subject-Namespace `kubernetes-mcp`.
- [x] Readiness und Runbook aktualisieren: bestätigte Live-Fakten, offene
  Abnahmefälle, Credential-Rotation und sichere Renderhinweise klar trennen.
- [x] `nix develop --command just validate`: alle Gates bestanden.
- [ ] Diff auf Scope und Geheimnisse prüfen; Review durchführen, Fehler beheben.
- [ ] Nur diese Änderungen committen, pushen und PR erstellen.
- [ ] Nach erfolgreichen CI-/Review-Gates PR mergen; keine Gates umgehen.
- [ ] ArgoCD-Sync und neue MCP-Leserechte im Namespace prüfen. Clusterstatus,
  Backup/endWal, Policy und EndpointSlice abnehmen; HTTPS-Health wiederholen.
- [ ] Resultate dokumentieren und operative Dokumentation nach
  `192.168.23.19:/root/ansible/kellerio-docs/` kopieren, sofern erreichbar.

## Selbstprüfung

Alle Entwurfsverträge sind Task 1 zugeordnet; die fünf Review-Fälle werden
durch dessen Tests abgedeckt. Keine App-Verhaltensänderung oder automatische
Credential-Rotation. Hubble-/UI-/Switchover-/Restore-Nachweise bleiben
separate Betriebsschritte, nicht implizite PASS-Meldungen.
