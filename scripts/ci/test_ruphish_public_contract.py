from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]
PHISH_HOST = 'urlaub.kniff-agentur.de'


class RuphishPublicContract(unittest.TestCase):
    """Vertrag der ersten Kampagne: nur der Phish-Listener wird oeffentlich.

    Der Admin-Ingress bleibt intern (Allowlist), der Mailer ist aktiv, der
    Egress bleibt auf mx02 begrenzt. Ein Abweichen blockiert die Abnahme.
    """

    @classmethod
    def setUpClass(cls):
        # Gleiches Muster wie test_ruphish_mcp_rbac: das echte Overlay ohne
        # KSOPS/Secrets bauen, damit die asserts die gerenderte Realitaet
        # treffen und nicht die Quelldateien.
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

    def doc(self, kind, name):
        matches = [doc for doc in self.docs if doc['kind'] == kind
                   and doc['metadata']['name'] == name]
        self.assertEqual(len(matches), 1, f'expected one {kind}/{name}')
        return matches[0]

    def config(self):
        cm = self.doc('ConfigMap', 'ruphish-config')
        return json.loads(cm['data']['config.json'])

    def container(self):
        pod = self.doc('Deployment', 'ruphish')['spec']['template']['spec']
        self.assertEqual(len(pod['containers']), 1)
        return pod['containers'][0]

    def test_phish_listener_binds_all_interfaces_and_mailer_enabled(self):
        cfg = self.config()
        self.assertEqual(cfg['phish_server']['listen_url'], '0.0.0.0:8081')
        self.assertNotIn('--disable-mailer', self.container().get('args', []))

    def test_proxy_trust_and_smtp_policy_entries(self):
        cfg = self.config()
        self.assertIn('10.244.0.0/16',
                      cfg['domain_verification']['trusted_proxies'])
        # SMTP-Submission geht an mail.jit-creatives.de (oeffentliche IP):
        # keine allowed_internal_hosts-Eintraege noetig; intern bliebe
        # ohne Eintrag gesperrt (Policy verweigert interne Ziele).
        self.assertEqual(cfg['admin_server'].get('allowed_internal_hosts'),
                         None)

    def test_phish_service_and_container_port(self):
        svc = self.doc('Service', 'ruphish-phish')
        port = svc['spec']['ports'][0]
        self.assertEqual(port['port'], 8081)
        self.assertEqual(port['targetPort'], 'phish')
        ports = self.container()['ports']
        self.assertIn({'name': 'phish', 'containerPort': 8081}, ports)

    def test_phish_ingress_public_without_allowlist_but_ratelimited(self):
        ing = self.doc('Ingress', 'ruphish-phish')
        annotations = ing['metadata'].get('annotations', {})
        snippets = annotations.get('nginx.org/server-snippets', '')
        self.assertNotIn('deny all', snippets,
                         'Phish-Ingress darf keine Allowlist haben')
        self.assertTrue(annotations.get('nginx.org/limit-rps'),
                        'Phish-Ingress braucht ein Rate-Limit')
        self.assertEqual(annotations.get('cert-manager.io/cluster-issuer'),
                         'letsencrypt-prod')
        rule = ing['spec']['rules'][0]
        self.assertEqual(rule['host'], PHISH_HOST)
        self.assertEqual(ing['spec']['tls'][0]['hosts'], [PHISH_HOST])
        backend = rule['http']['paths'][0]['backend']['service']
        self.assertEqual(backend['name'], 'ruphish-phish')

    def test_admin_ingress_stays_internal(self):
        ing = self.doc('Ingress', 'ruphish')
        snippets = ing['metadata']['annotations']['nginx.org/server-snippets']
        for line in ('allow 192.168.0.0/16;', 'allow 100.64.0.0/10;',
                     'deny all;'):
            self.assertIn(line, snippets,
                          f'Admin-Ingress muss {line} behalten')
        self.assertNotEqual(ing['spec']['rules'][0]['host'], PHISH_HOST)

    def ports_of(self, rule):
        ports = set()
        for block in rule.get('toPorts', []):
            for p in block.get('ports', []):
                ports.add(str(p.get('port')))
        return ports

    def test_cnp_phish_ingress_and_smtp_egress(self):
        cnp = self.doc('CiliumNetworkPolicy', 'ruphish')['spec']
        ingress_8081 = [
            rule for rule in cnp['ingress']
            if '8081' in self.ports_of(rule)
        ]
        self.assertTrue(ingress_8081, 'CNP braucht Ingress 8081 vom nginx')
        for rule in ingress_8081:
            sources = [e.get('matchLabels', {}).get(
                'k8s:io.kubernetes.pod.namespace')
                for e in rule.get('fromEndpoints', [])]
            self.assertTrue(sources and all(s == 'ingress-nginx' for s in sources),
                            '8081 nur vom ingress-nginx')
        smtp = [
            rule for rule in cnp['egress']
            if any(cidr == '87.191.135.42/32'
                   for cidr in rule.get('toCIDR', []))
        ]
        self.assertTrue(smtp,
                        'CNP braucht Egress zu mail05 87.191.135.42')
        for rule in smtp:
            self.assertEqual(self.ports_of(rule), {'587'},
                             'mail05 nur auf Submission-Port 587')
        # Kernregeln unveraendert: DNS und DB bleiben erlaubt.
        all_egress = yaml.safe_dump(cnp['egress'])
        self.assertIn('kube-dns', all_egress)
        self.assertIn('5432', all_egress)

    def test_gatus_monitors_public_host_and_config_names_it(self):
        values = yaml.safe_load(
            (ROOT / 'apps/base/gatus/values.yaml').read_text())
        urls = [ep.get('url')
                for ep in values.get('config', {}).get('endpoints', [])]
        self.assertTrue(
            any(u and u.startswith(f'https://{PHISH_HOST}') for u in urls),
            f'Gatus muss {PHISH_HOST} ueberwachen')
        cluster_cfg = yaml.safe_load(
            (ROOT / 'apps/overlays/main/cluster-config.yaml').read_text())
        hosts = cluster_cfg.get('data', cluster_cfg)
        self.assertEqual(hosts.get('host_ruphish_phish'), PHISH_HOST)


if __name__ == '__main__':
    unittest.main()
