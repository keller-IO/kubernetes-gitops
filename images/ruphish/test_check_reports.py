"""The gate must reject missing/failed source scans even when the OS is clean."""

import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SOURCE = "9a78628196533f7e09301a16f8133f4e9b73b3ca"
IMAGE = "sha256:" + "a" * 64
LOCKS = {"cargo": "1" * 64, "npm_root": "2" * 64, "npm_ui": "3" * 64}


def clean_bundle():
    reports = {}
    for name in ("cargo", "npm_root", "npm_ui"):
        report = {
            "source_commit": SOURCE, "lock_sha256": LOCKS[name], "exit_code": 0,
        }
        if name == "cargo":
            report.update(tool_version="cargo-deny 0.19.9", packages=12, diagnostics=[])
        else:
            report["data"] = {
                "auditReportVersion": 2, "vulnerabilities": {},
                "metadata": {
                    "dependencies": {"total": 10},
                    "vulnerabilities": {
                        "info": 0, "low": 0, "moderate": 0,
                        "high": 0, "critical": 0, "total": 0,
                    },
                },
            }
        reports[name] = report
    reports["image"] = {
        "image_id": IMAGE, "exit_code": 0,
        "data": {
            "SchemaVersion": 2,
            "Metadata": {
                "ImageID": IMAGE,
                "OS": {"Family": "debian", "Name": "12", "EOSL": False},
            },
            "Results": [{
                "Class": "os-pkgs", "Type": "debian",
                "Packages": [{"Name": "libc6"}], "Vulnerabilities": [],
            }],
        },
    }
    return {
        "schema": 1, "source_commit": SOURCE, "image_id": IMAGE,
        "source_patches": json.loads(
            Path(__file__).with_name("inputs.json").read_text())["source_patches"],
        "published": False, "lock_sha256": dict(LOCKS), "reports": reports,
    }


class ReportGateTests(unittest.TestCase):
    def test_previous_build_without_storage_phase_diagnostics_cannot_pass_source_gate(self):
        bundle = clean_bundle()
        bundle["source_patches"] = [
            patch for patch in bundle["source_patches"]
            if patch["file"] != "patches/0007-storage-phase-diagnostics.patch"
        ]
        self.assertTrue(self.module().check_sources(bundle))

    def test_previous_build_without_serde_update_cannot_pass_source_gate(self):
        bundle = clean_bundle()
        bundle["source_patches"] = [
            patch for patch in bundle["source_patches"]
            if patch["file"] != "patches/0006-serde-family-1.0.230.patch"
        ]
        self.assertTrue(self.module().check_sources(bundle))

    def test_previous_build_without_security_update_cannot_pass_source_gate(self):
        bundle = clean_bundle()
        bundle["source_patches"] = [
            patch for patch in bundle["source_patches"]
            if patch["file"] != "patches/0005-mail-json-security.patch"
        ]
        self.assertTrue(self.module().check_sources(bundle))

    def test_previous_build_without_diagnostics_cannot_pass_source_gate(self):
        bundle = clean_bundle()
        bundle["source_patches"] = [
            patch for patch in bundle["source_patches"]
            if patch["file"] != "patches/0004-readiness-diagnostics.patch"
        ]
        self.assertTrue(self.module().check_sources(bundle))

    def test_patch_provenance_must_match_approved_build_inputs(self):
        for patches in (None, [], [{"file": "unapproved.patch", "sha256": "a" * 64}]):
            with self.subTest(patches=patches):
                bundle = clean_bundle()
                bundle["source_patches"] = patches
                self.assertTrue(self.gate(bundle))

    def module(self):
        path = Path(__file__).with_name("check_reports.py")
        self.assertTrue(path.exists(), "Ruphish report gate is missing")
        spec = importlib.util.spec_from_file_location("ruphish_reports", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def gate(self, bundle):
        return self.module().check_reports(bundle)

    def browser_bundle(self):
        inputs = json.loads(Path(__file__).with_name("browser-inputs.json").read_text())
        npm = copy.deepcopy(clean_bundle()["reports"]["npm_root"])
        npm["lock_sha256"] = inputs["lock_sha256"]
        scan = copy.deepcopy(clean_bundle()["reports"]["image"])
        scan["data"]["Results"][0]["Vulnerabilities"] = [
            {"VulnerabilityID": "CVE-2026-1", "Severity": "HIGH"}]
        return {"schema": 1, "source_commit": SOURCE, "inputs": inputs, "published": False,
                "image_id": IMAGE, "reports": {"npm_browser": npm, "image": scan}}

    def test_browser_tools_gate_npm_but_only_record_os_findings(self):
        check = self.module().check_browser_tools
        self.assertEqual([], check(self.browser_bundle()))
        changes = {
            "npm_high": lambda b: b["reports"]["npm_browser"]["data"]["metadata"][
                "vulnerabilities"].update(high=1, total=1),
            "other_lock": lambda b: b["reports"]["npm_browser"].update(lock_sha256="f" * 64),
            "missing_npm": lambda b: b["reports"].pop("npm_browser"),
            "missing_scan": lambda b: b["reports"].pop("image"),
            "scan_other_image": lambda b: b["reports"]["image"]["data"]["Metadata"].update(
                ImageID="sha256:" + "b" * 64),
            "other_inputs": lambda b: b["inputs"].update(playwright="1.0.0"),
            "published": lambda b: b.update(published=True),
        }
        for name, change in changes.items():
            with self.subTest(change=name):
                bundle = self.browser_bundle()
                change(bundle)
                self.assertTrue(check(bundle))

    def test_source_preflight_does_not_require_image_but_requires_all_sources(self):
        bundle = clean_bundle()
        del bundle["reports"]["image"]
        self.assertEqual([], self.module().check_sources(bundle))
        del bundle["reports"]["cargo"]
        self.assertTrue(self.module().check_sources(bundle))

    def test_accepts_complete_successful_source_and_runtime_coverage(self):
        self.assertEqual([], self.gate(clean_bundle()))

    def test_clean_os_scan_alone_is_not_source_dependency_coverage(self):
        bundle = clean_bundle()
        bundle["reports"] = {"image": bundle["reports"]["image"]}
        self.assertTrue(self.gate(bundle))

    def test_rejects_each_missing_report(self):
        for name in ("cargo", "npm_root", "npm_ui", "image"):
            with self.subTest(name=name):
                bundle = clean_bundle()
                del bundle["reports"][name]
                self.assertTrue(self.gate(bundle))

    def test_rejects_wrong_source_even_if_report_sources_match_it(self):
        bundle = clean_bundle()
        bundle["source_commit"] = "b" * 40
        for name in LOCKS:
            bundle["reports"][name]["source_commit"] = "b" * 40
        self.assertTrue(self.gate(bundle))

    def test_rejects_reports_for_other_lockfiles_or_sources(self):
        for name in LOCKS:
            for field, value in (("lock_sha256", "f" * 64),
                                 ("source_commit", "b" * 40)):
                with self.subTest(name=name, field=field):
                    bundle = clean_bundle()
                    bundle["reports"][name][field] = value
                    self.assertTrue(self.gate(bundle))

    def test_rejects_failed_cargo_and_empty_package_inventory(self):
        for change in ({"exit_code": 1}, {"exit_code": True}, {"packages": 0},
                       {"tool_version": "cargo-deny unpinned"},
                       {"diagnostics": [{"fields": {"severity": "error"}}]}):
            with self.subTest(change=change):
                bundle = clean_bundle()
                bundle["reports"]["cargo"].update(change)
                self.assertTrue(self.gate(bundle))

    def test_malformed_cargo_diagnostic_cannot_hide_an_error(self):
        bundle = clean_bundle()
        bundle["reports"]["cargo"]["diagnostics"] = [{"fields": []}]
        self.assertTrue(self.gate(bundle))

    def test_rejects_npm_high_or_critical_and_failed_audit_service(self):
        for name in ("npm_root", "npm_ui"):
            for severity in ("high", "critical"):
                with self.subTest(name=name, severity=severity):
                    bundle = clean_bundle()
                    report = bundle["reports"][name]
                    report["exit_code"] = 1
                    counts = report["data"]["metadata"]["vulnerabilities"]
                    counts[severity] = counts["total"] = 1
                    self.assertTrue(self.gate(bundle))
            bundle = clean_bundle()
            bundle["reports"][name]["data"] = {"error": {"code": "EAUDITNOLOCK"}}
            self.assertTrue(self.gate(bundle))

    def test_medium_npm_findings_remain_visible_without_false_tool_failure(self):
        bundle = clean_bundle()
        report = bundle["reports"]["npm_ui"]
        report["exit_code"] = 1
        report["data"]["metadata"]["vulnerabilities"].update(moderate=1, total=1)
        self.assertEqual([], self.gate(bundle))

    def test_rejects_empty_npm_audit_or_nonfinding_exit_failure(self):
        for change in ("empty", "zero_packages", "exit_failure"):
            bundle = clean_bundle()
            report = bundle["reports"]["npm_root"]
            if change == "empty":
                report["data"] = {}
            elif change == "zero_packages":
                report["data"]["metadata"]["dependencies"]["total"] = 0
            else:
                report["exit_code"] = 1
            self.assertTrue(self.gate(bundle))

    def test_rejects_inconsistent_npm_counts(self):
        bundle = clean_bundle()
        bundle["reports"]["npm_ui"]["data"]["metadata"]["vulnerabilities"]["moderate"] = 1
        self.assertTrue(self.gate(bundle))

    def test_rejects_wrong_image_identity_and_os_scanner_blindness(self):
        for change in ("wrapper", "metadata", "missing_os", "empty_packages", "eol"):
            with self.subTest(change=change):
                bundle = clean_bundle()
                report = bundle["reports"]["image"]
                if change == "wrapper":
                    report["image_id"] = "sha256:" + "b" * 64
                elif change == "metadata":
                    report["data"]["Metadata"]["ImageID"] = "sha256:" + "b" * 64
                elif change == "missing_os":
                    report["data"]["Results"] = []
                elif change == "empty_packages":
                    report["data"]["Results"][0]["Packages"] = []
                else:
                    report["data"]["Metadata"]["OS"]["EOSL"] = True
                self.assertTrue(self.gate(bundle))

    def test_rejects_high_critical_and_malformed_runtime_findings(self):
        for vulnerability in (
            {"Severity": "HIGH"}, {"Severity": "CRITICAL"}, {}, None,
        ):
            bundle = clean_bundle()
            bundle["reports"]["image"]["data"]["Results"][0]["Vulnerabilities"] = [
                vulnerability
            ]
            self.assertTrue(self.gate(bundle))

    def test_rejects_invalid_report_shapes_and_publication(self):
        for bundle in (None, {}, [], {"schema": 2}, copy.deepcopy(clean_bundle())):
            if isinstance(bundle, dict) and bundle.get("schema") == 1:
                bundle["published"] = True
            self.assertTrue(self.gate(bundle))

    def test_boolean_is_not_a_schema_version(self):
        bundle = clean_bundle()
        bundle["schema"] = True
        self.assertTrue(self.gate(bundle))

    def test_cli_rejects_corrupt_json_and_never_prints_success(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.json"
            path.write_text("{")
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("check_reports.py")), str(path)],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(0, result.returncode)
            self.assertIn("Cannot read report bundle", result.stderr)
            self.assertNotIn("passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
