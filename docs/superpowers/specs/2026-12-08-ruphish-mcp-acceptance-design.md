# Ruphish: begrenzter MCP-Lesezugriff für die Abnahme

## Ziel und Freigabe

Am 08.12.2026 hat der Nutzer den begrenzten RBAC-Fix mit Tests,
Abnahmedokumentation, PR und GitOps-Rollout freigegeben. Die bestehende
Abnahme ist unvollständig, weil der MCP-Serviceaccount CNPG-Ressourcen,
CiliumNetworkPolicies und EndpointSlices in `ruphish` nicht lesen darf.

## Ansätze

- ClusterRole erweitern: wenig YAML, aber unnötiger clusterweiter Zugriff.
- **Gewählt:** Role und RoleBinding nur in `ruphish`, mit der App verwaltet.
  Keine Erweiterung des bestehenden clusterweiten MCP-Zugriffs; der App-Overlay
  sichert den Namespace und den Lebenszyklus der zusätzlichen Rechte.
- Andere Credentials verwenden: würde den ausdrücklich gewünschten MCP-Weg
  umgehen und behebt dessen fehlende Diagnosefähigkeit nicht.

## Vertrag

`apps/base/ruphish/mcp-reader.yaml` definiert Role und RoleBinding
`ruphish-mcp-reader` im Namespace `ruphish`. Ausschließlich `get`, `list`,
`watch` auf:

- `postgresql.cnpg.io`: `clusters`, `backups`, `scheduledbackups`
- `cilium.io`: `ciliumnetworkpolicies`
- `discovery.k8s.io`: `endpointslices`

Einziger Binding-Subject: ServiceAccount `kubernetes-mcp-sa` im Namespace
`kubernetes-mcp`. Keine Wildcards, Secrets, Proxy-/Exec-Zugriffe, Schreibrechte
oder neuen ClusterRoleBindings. Keine Änderungen an App-Probes, Images,
Netzwerkfreigaben, DB-Policy oder Zugangsdaten.

## Abnahme und Grenzen

Tests prüfen exakte Regeln, Namespace, Binding und Kustomize-Einbindung.
Renderprüfungen verwenden synthetische Secrets; entschlüsselte Renderausgaben
dürfen nicht in Logs gelangen. `just validate` sowie Review vor dem Merge.
ArgoCD rollt nach dem Merge automatisch aus; danach MCP-Leseprüfungen und
App-Health wiederholen. Keine direkten Clusteränderungen.

Read-only-Befunde vom 08.12.: ArgoCD Synced/Healthy, drei bereite Pods,
interner HTTPS-Readiness-Check 200 mit HSTS und erfolgreiche WAL-Archivierung
im Primary-Log. Vier App-Neustarts beim DB-Erststart sowie ein späteres
Readiness-503 bleiben Beobachtungen, keine bewiesenen Probe-Defekte.
Hubble, UI/Klick/CSV, Switchover und Restore bleiben offen.

Beim ersten lokalen Render gelangten entschlüsselte Secrets in die
Toolausgabe. Keine Werte hier wiedergeben. Rotation von Registry-, Backup-
und Bootstrap-Zugangsdaten ist separat abzustimmen; keine stille Rotation
im Rahmen dieses RBAC-Fixes.
