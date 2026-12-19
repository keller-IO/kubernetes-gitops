# MCP: Healthy ist keine vollständige Abnahme

## Befund am 08.12.2026

`argocd/app-ruphish` war Synced/Healthy und drei Pods bereit. Trotzdem
lieferten MCP-Abfragen für `Cluster/ruphish-pg`, CNPG-Backups,
`CiliumNetworkPolicy/ruphish` und EndpointSlices `Forbidden`.
`infrastructure/base/kubernetes-mcp/rbac.yaml` enthält diese API-Gruppen
bewusst nicht; bereite Pods belegen keine lesbaren oder wiederherstellbaren
Backups. Erfolgreiche WAL-Archivierung im Pod-Log ersetzt keinen Restore.

## Korrektur und Prävention

Mit der App verwaltete Role/RoleBinding `ruphish-mcp-reader` gewähren dem
ServiceAccount `kubernetes-mcp/kubernetes-mcp-sa` nur im Namespace
`ruphish` `get/list/watch` auf die fünf benötigten Ressourcentypen.
Die bestehende ClusterRole wird nicht erweitert.

`scripts/ci/test_ruphish_mcp_rbac.py` schützt die exakte Ressourcen-/Verbliste,
Role-Referenz und Namespace-Grenze. Der Test rendert das echte Overlay mit
einer temporären App-Kopie ohne Secret-Generator und prüft insbesondere,
dass der Namespace-Transformer den fremden ServiceAccount nicht umschreibt.
Er blockiert auch die Verlagerung der neuen API-Gruppen in die MCP-ClusterRole.
`just validate` führt diese Tests aus.

## Separater Render-Fallstrick

Ein ungefiltertes `nix develop --command bash scripts/render.sh
apps/overlays/main/ruphish` gab im selben Audit entschlüsselte Secrets in
die Toolausgabe aus: das lokale Render-Skript aktiviert KSOPS und nutzt
vorhandene Schlüssel. Der Read-only-MCP schützt nicht vor lokalen SOPS-
Schlüsseln. Keine Werte ins Git übernehmen; betroffene Credentials
abgestimmt rotieren, ohne bestehende Pulls/Backups unkontrolliert zu brechen.

Für Prüfungen `just validate` nutzen. Dessen bestehender
`scripts/ci/render-all.sh` überschreibt die SOPS-Schlüsselumgebung und
rendert synthetische Payloads. Ob jemand einen direkten Render in einem
Agent-Tool ungefiltert ausgibt, ist kein durch Repository-CI allein
erzwingbares Muster; die sichere Teststrecke ist bereits automatisiert.

Details und verbleibende operative Lücken:
[Abnahmeprotokoll](../runbooks/ruphish-cluster-acceptance.md).
