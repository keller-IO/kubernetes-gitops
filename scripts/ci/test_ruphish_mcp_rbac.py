from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]


class RuphishMcpRbac(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Exercise the actual overlay/namespace transformation, without invoking
        # KSOPS or even copying encrypted credentials into the test directory.
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            base = root / 'apps/base/ruphish'
            overlay = root / 'apps/overlays/main/ruphish'
            shutil.copytree(ROOT / 'apps/base/ruphish', base,
                            ignore=shutil.ignore_patterns('*.sops.yaml'))
            shutil.copytree(ROOT / 'apps/overlays/main/ruphish', overlay)
            path = base / 'kustomization.yaml'
            config = yaml.safe_load(path.read_text())
            config.pop('generators')
            path.write_text(yaml.safe_dump(config))
            result = subprocess.run(
                ['kustomize', 'build', str(overlay)],
                check=True, capture_output=True, text=True,
            )
            cls.docs = list(yaml.safe_load_all(result.stdout))

    def resource(self, kind):
        matches = [doc for doc in self.docs if doc['kind'] == kind
                   and doc['metadata']['name'] == 'ruphish-mcp-reader']
        self.assertEqual(len(matches), 1, f'expected one {kind}/ruphish-mcp-reader')
        return matches[0]

    def test_role_grants_exact_diagnostic_resources_read_only(self):
        # Missing a resource blocks acceptance; extra resources/verbs broaden
        # access beyond the approved contract (including wildcard/secret access).
        role = self.resource('Role')
        self.assertEqual(role['metadata']['namespace'], 'ruphish')
        self.assertCountEqual(role['rules'], [
            {'apiGroups': ['postgresql.cnpg.io'],
             'resources': ['clusters', 'backups', 'scheduledbackups'],
             'verbs': ['get', 'list', 'watch']},
            {'apiGroups': ['cilium.io'],
             'resources': ['ciliumnetworkpolicies'],
             'verbs': ['get', 'list', 'watch']},
            {'apiGroups': ['discovery.k8s.io'],
             'resources': ['endpointslices'],
             'verbs': ['get', 'list', 'watch']},
        ])

    def test_binding_targets_only_mcp_serviceaccount_and_namespaced_role(self):
        # Kustomize must not rewrite this cross-namespace subject to ruphish.
        binding = self.resource('RoleBinding')
        self.assertEqual(binding['metadata']['namespace'], 'ruphish')
        self.assertEqual(binding['roleRef'], {
            'apiGroup': 'rbac.authorization.k8s.io',
            'kind': 'Role',
            'name': 'ruphish-mcp-reader',
        })
        self.assertEqual(binding['subjects'], [{
            'kind': 'ServiceAccount',
            'name': 'kubernetes-mcp-sa',
            'namespace': 'kubernetes-mcp',
        }])

    def test_diagnostic_grants_do_not_become_cluster_wide(self):
        self.resource('Role')
        self.assertFalse(any(doc['kind'] in {'ClusterRole', 'ClusterRoleBinding'}
                             for doc in self.docs))
        path = ROOT / 'infrastructure/base/kubernetes-mcp/rbac.yaml'
        for doc in yaml.safe_load_all(path.read_text()):
            for rule in doc.get('rules', []):
                self.assertFalse(
                    {'postgresql.cnpg.io', 'cilium.io', 'discovery.k8s.io', '*'}
                    & set(rule.get('apiGroups', [])),
                    'Ruphish diagnostic rights must not enter the MCP ClusterRole',
                )


if __name__ == '__main__':
    unittest.main()
