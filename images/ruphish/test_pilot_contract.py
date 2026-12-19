"""Fast preflight/coverage checks; actual runtime tests run via ruphish-pilot."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_check_reports import clean_bundle


def module():
    path = Path(__file__).with_name("pilot_contract.py")
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("pilot_contract", path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


class PilotContractTests(unittest.TestCase):
    def implementation(self):
        result = module()
        self.assertIsNotNone(result, "Pilot contract implementation is missing")
        return result

    def test_unpassed_or_incomplete_artifact_rejected_before_container_access(self):
        implementation = self.implementation()
        for change in ("unpassed", "missing_scan", "wrong_source", "wrong_inputs"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                bundle = clean_bundle()
                bundle.update(gates_passed=True, inputs=json.loads(
                    Path(__file__).with_name("inputs.json").read_text()))
                if change == "unpassed":
                    bundle["gates_passed"] = False
                elif change == "missing_scan":
                    del bundle["reports"]["npm_ui"]
                elif change == "wrong_source":
                    bundle["source_commit"] = "0" * 40
                else:
                    bundle["inputs"]["runtime"] = "unapproved:latest"
                path = Path(directory) / "artifact.json"
                path.write_text(json.dumps(bundle))
                with self.assertRaises(ValueError):
                    implementation.validate_artifact(path)

    def test_all_required_runtime_cases_must_pass_without_skip(self):
        implementation = self.implementation()
        names = {
            "test_wrong_db_password_fails_closed",
            "test_wrong_ca_fails_closed",
            "test_wrong_hostname_fails_closed",
            "test_health_and_hardening",
            "test_auth_password_change_and_csrf",
            "test_click_only_events_without_mailer",
            "test_replacement_preserves_postgres_state",
            "test_restore_into_new_database",
            "test_browser_admin_ui_flow",
            "test_logs_do_not_contain_secrets",
        }
        self.assertEqual(names, set(implementation.REQUIRED_TESTS))
        complete = {name: "passed" for name in names}
        self.assertEqual([], implementation.check_results(complete))
        for name in names:
            for value in (None, "skipped", "failed"):
                with self.subTest(name=name, value=value):
                    results = dict(complete)
                    if value is None:
                        del results[name]
                    else:
                        results[name] = value
                    self.assertTrue(implementation.check_results(results))

    def test_cleanup_rejects_resource_without_exact_run_label(self):
        implementation = self.implementation()
        implementation.require_owned({"io.keller.ruphish-pilot": "run-a"}, "run-a")
        for labels in ({}, {"io.keller.ruphish-pilot": "run-b"}):
            with self.assertRaises(ValueError):
                implementation.require_owned(labels, "run-a")

    def test_curl_response_keeps_cookie_rotation_and_csv_bytes(self):
        implementation = self.implementation()
        response = (
            b"HTTP/1.1 200 OK\r\nSet-Cookie: ruphish.sid=rotated; HttpOnly\r\n"
            b"Content-Type: text/csv\r\n\r\nemail,time\r\nsynthetic@example.test,2026-12-02T00:00:00Z\r\n"
        )
        status, headers, body = implementation.parse_response(response)
        self.assertEqual(200, status)
        self.assertEqual(["ruphish.sid=rotated; HttpOnly"], headers["set-cookie"])
        self.assertTrue(body.startswith(b"email,time\r\n"))
        with self.assertRaises(ValueError):
            implementation.parse_response(b"not an HTTP response")

    def test_csv_export_correlates_with_api_click_events(self):
        implementation = self.implementation()
        click = {"id": 7, "recipient_id": 3, "email": "synthetic@example.test",
                 "time": "2026-12-02T00:00:00Z"}
        row = {"Event ID": "7", "Recipient ID": "3", "Email": "synthetic@example.test",
               "Time (UTC)": "2026-12-02T00:00:00Z", "Event": "Clicked Link"}
        created = dict(row, **{"Event ID": "1", "Event": "Campaign Created"})
        self.assertTrue(implementation.export_matches_clicks([created, row], [click]))
        for broken in ({"Event ID": "8"}, {"Event": "Email Opened"},
                       {"Time (UTC)": "2026-12-02T00:00:01Z"}, {"Recipient ID": ""}):
            with self.subTest(broken=broken):
                self.assertFalse(implementation.export_matches_clicks(
                    [dict(row, **broken)], [click]))
        self.assertFalse(implementation.export_matches_clicks([row, row], [click]))
        self.assertFalse(implementation.export_matches_clicks([], []))

    def test_browser_report_requires_every_step_and_no_browser_errors(self):
        implementation = self.implementation()

        def clean():
            return {"steps": list(implementation.BROWSER_STEPS), "error": None, "campaign_id": 1,
                    "page_errors": [], "console_errors": [], "csp_violations": [],
                    "failed_requests": [], "external_requests": [],
                    "http_errors": [{"phase": "bootstrap_password_rejected", "status": 401,
                                     "method": "POST", "path": "/auth/login"}]}

        self.assertEqual([], implementation.browser_report_errors(clean()))
        defects = {
            "no_report": None,
            "error": {"error": "password_changed_in_ui: timeout"},
            "missing_step": {"steps": list(implementation.BROWSER_STEPS)[:-1]},
            "page_error": {"page_errors": ["boom"]},
            "console_error": {"console_errors": ["CSP violation: script-src"]},
            "csp": {"csp_violations": ["http://127.0.0.1:3333/"]},
            "failed_request": {"failed_requests": ["/assets/app.wasm net::ERR_FAILED"]},
            "external": {"external_requests": ["https://cdn.example"]},
            "missing_key": {"page_errors": None},
            "http_elsewhere": {"http_errors": [{"phase": "group_created", "status": 500,
                                                "method": "POST", "path": "/api/groups/"}]},
            "no_campaign": {"campaign_id": None},
        }
        for name, change in defects.items():
            with self.subTest(defect=name):
                report = None if change is None else {**clean(), **change}
                self.assertTrue(implementation.browser_report_errors(report))

    def test_unverified_browser_tools_rejected(self):
        implementation = self.implementation()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "browser-tools.json"
            for content in ("{", "[]", json.dumps({"schema": 1, "gates_passed": True})):
                with self.subTest(content=content):
                    path.write_text(content)
                    with self.assertRaises(ValueError):
                        implementation.validate_browser_tools(path)

    def test_cli_malformed_artifact_has_no_success(self):
        implementation = self.implementation()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "artifact.json"
            path.write_text("{")
            result = subprocess.run(
                [sys.executable, implementation.__file__, str(path), str(Path(directory) / "out"),
                 str(Path(directory) / "browser-tools.json")],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(0, result.returncode)
            self.assertIn("Artifact rejected", result.stderr)
            self.assertNotIn("passed", result.stdout)
            self.assertFalse((Path(directory) / "out/pilot.json").exists())

    def test_log_verification_failure_still_cleans_real_secret_directory(self):
        implementation = self.implementation()
        with tempfile.TemporaryDirectory() as directory:
            class Fixture:
                def __init__(self):
                    self.secret = tempfile.TemporaryDirectory(dir=directory)
                    self.path = Path(self.secret.name)
                    (self.path / "secret").write_text("synthetic secret")

                def check_logs(self):
                    raise AssertionError("Synthetic log check failure")

                def close(self):
                    self.secret.cleanup()

            fixture = Fixture()
            with self.assertRaises(AssertionError):
                implementation.finish_lab(fixture)
            self.assertFalse(fixture.path.exists())

    def test_json_array_is_rejected_as_artifact_not_python_crash(self):
        implementation = self.implementation()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "artifact.json"
            path.write_text("[]")
            with self.assertRaises(ValueError):
                implementation.validate_artifact(path)

    def test_kernel_route_check_rejects_default_route_without_requiring_ip_tool(self):
        implementation = self.implementation()
        header = "Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window IRTT\n"
        connected = "eth0 000012AC 00000000 0001 0 0 0 0000FFFF 0 0 0\n"
        implementation.check_no_default_route(header + connected)
        default = "eth0 00000000 010012AC 0003 0 0 0 00000000 0 0 0\n"
        for routes in (header + connected + default, "", "bad routing data"):
            with self.subTest(routes=routes), self.assertRaises(ValueError):
                implementation.check_no_default_route(routes)

    def test_campaign_review_names_are_not_sent_as_create_fields(self):
        implementation = self.implementation()
        reviewed = {
            "groups": [{"id": 3, "revision": "2", "name": "Synthetic group"}],
            "template": {"id": 4, "revision": "1", "name": "Synthetic template"},
            "page": {"id": 5, "revision": "1", "name": "Form-free"},
            "smtp": {"id": 6, "revision": "1", "name": "Disabled"},
        }
        self.assertEqual({
            "groups": [{"id": 3, "revision": "2"}],
            "template": {"id": 4, "revision": "1"},
            "page": {"id": 5, "revision": "1"},
            "smtp": {"id": 6, "revision": "1"},
        }, implementation.reviewed_selection_refs(reviewed))

    def test_diagnostics_redact_all_known_credentials_before_truncation(self):
        implementation = self.implementation()
        text = "fatal: synthetic-secret-value and another-synthetic-value"
        result = implementation.redact(text, ["synthetic-secret-value", "another-synthetic-value"])
        self.assertNotIn("synthetic-secret-value", result)
        self.assertNotIn("another-synthetic-value", result)
        self.assertEqual("fatal: [REDACTED] and [REDACTED]", result)


if __name__ == "__main__":
    unittest.main()
