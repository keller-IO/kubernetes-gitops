"""Verify patches against their recorded identity before modifying source."""

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest

PATCH = """diff --git a/message b/message
--- a/message
+++ b/message
@@ -1 +1 @@
-old
+new
"""

# Minimal real pre-update package records, plus a non-target sentinel. The
# actual approved patch is applied, not reimplemented by this fixture.
SECURITY_LOCK = '''version = 4

[[package]]
name = "untouched"
version = "1.0.0"

[[package]]
name = "email-encoding"
version = "0.4.3"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "9f690ae2169f2ceb3f45b28b6fcd8fa16839f2f5c8818546774b9425f5f71004"
dependencies = [
 "base64 0.23.1",
 "memchr",
]

[[package]]
name = "lettre"
version = "0.11.24"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "f294f3d7cdb313e578acef7d7727d4e8d897e0fcd0d6d58c19959cec95073f19"
dependencies = [
 "async-trait",
 "base64 0.23.1",
 "email-encoding",
 "email_address",
 "fastrand",
 "futures-io",
 "futures-util",
 "httpdate",
 "idna",
 "mime",
 "nom 8.0.0",
 "percent-encoding",
 "quoted_printable",
 "rustls",
 "socket2",
 "tokio",
 "tokio-rustls",
 "url",
 "webpki-roots",
]

[[package]]
name = "serde_json"
version = "1.0.154"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "e7e9cc8b1b85264074fbcc02a88680c4096b1e47df8f739dceb03bf482f04bd6"
dependencies = [
 "itoa",
 "memchr",
 "serde",
 "serde_core",
 "zmij",
]
'''

SERDE_LOCK = '''version = 4

[[package]]
name = "untouched"
version = "1.0.0"

[[package]]
name = "serde"
version = "1.0.229"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "4148590afebada386688f18773da617792bf2ef03ffc1e4cbd2b1d45b023e0ba"
dependencies = [
 "serde_core",
 "serde_derive",
]

[[package]]
name = "serde_core"
version = "1.0.229"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "67dca2c9c51e58a4791a4b1ed58308b39c64224d349a935ab5039aa360942a48"
dependencies = [
 "serde_derive",
]

[[package]]
name = "serde_derive"
version = "1.0.229"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "e7a5d71263a5a7d47b41f6b3f06ba276f10cc18b0931f1799f710578e2309348"
dependencies = [
 "proc-macro2",
 "quote",
 "syn 3.0.9",
]
'''


class SourcePatchTests(unittest.TestCase):
    def test_storage_phase_patch_is_pinned_and_confined_to_health_sources(self):
        recipe = Path(__file__).parent
        entries = [
            entry for entry in json.loads(
                (recipe / "inputs.json").read_text())["source_patches"]
            if entry["file"] == "patches/0007-storage-phase-diagnostics.patch"
        ]
        self.assertEqual(len(entries), 1, "Storage phase patch must be pinned")
        patch = recipe / entries[0]["file"]
        self.assertEqual(
            entries[0]["sha256"], hashlib.sha256(patch.read_bytes()).hexdigest())
        result = subprocess.run(
            ["git", "apply", "--numstat", str(patch.resolve())],
            text=True, capture_output=True, check=True,
        )
        self.assertEqual(sorted(line.split("\t", 2)[2] for line in result.stdout.splitlines()), [
            "crates/ruphish-adapters/src/database/health.rs",
            "crates/ruphish-application/src/health.rs",
            "crates/ruphish-http/src/health.rs",
        ])

    def test_approved_serde_patch_changes_only_three_locked_identities(self):
        actual_recipe = Path(__file__).parent
        entries = [
            entry for entry in json.loads(
                (actual_recipe / "inputs.json").read_text())["source_patches"]
            if entry["file"] == "patches/0006-serde-family-1.0.230.patch"
        ]
        self.assertEqual(len(entries), 1, "Approved serde patch must be pinned")
        checksums = {
            "serde": "8437a8b4601ee770ce0c773480d21c760ee62f8fd64acfa662c4ab70a984f7a9",
            "serde_core": "10d1b8f4d9b0d838d1d99669695e4f1624eee663c864b8082bf19e9ee97d9d28",
            "serde_derive": "b0ae7ca74a3d1f19b1f0505dd53c9be96d8f4b54175516764124da7422cfb85e",
        }
        with tempfile.TemporaryDirectory() as directory:
            source, recipe = Path(directory) / "source", Path(directory) / "recipe"
            source.mkdir()
            (recipe / "patches").mkdir(parents=True)
            (source / "Cargo.lock").write_text(SERDE_LOCK)
            for entry in entries:
                shutil.copyfile(actual_recipe / entry["file"], recipe / entry["file"])
            (recipe / "inputs.json").write_text(json.dumps({"source_patches": entries}))
            self.assertEqual(entries, self.apply(source, recipe))
            expected = tomllib.loads(SERDE_LOCK)
            for package in expected["package"]:
                if package["name"] in checksums:
                    package["version"] = "1.0.230"
                    package["checksum"] = checksums[package["name"]]
            self.assertEqual(expected, tomllib.loads((source / "Cargo.lock").read_text()))
            self.assertEqual(["Cargo.lock"], sorted(p.name for p in source.iterdir()))

    def test_approved_security_patch_changes_only_three_locked_identities(self):
        actual_recipe = Path(__file__).parent
        entries = [
            entry for entry in json.loads(
                (actual_recipe / "inputs.json").read_text())["source_patches"]
            if entry["file"] == "patches/0005-mail-json-security.patch"
        ]
        self.assertEqual(len(entries), 1, "Approved security patch must be pinned")
        versions = {
            "email-encoding": (
                "0.4.4", "3a39e1f97267413d1585683852a5abb1dd99046e53ad175512f193565a1edc2b"),
            "lettre": (
                "0.11.26", "35263186e88019728d6587ceb8f70b0ce8fd1b9eb53de5b0707fbf9aecff237e"),
            "serde_json": (
                "1.0.157", "debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc"),
        }
        with tempfile.TemporaryDirectory() as directory:
            source, recipe = Path(directory) / "source", Path(directory) / "recipe"
            source.mkdir()
            (recipe / "patches").mkdir(parents=True)
            (source / "Cargo.lock").write_text(SECURITY_LOCK)
            for entry in entries:
                shutil.copyfile(actual_recipe / entry["file"], recipe / entry["file"])
            (recipe / "inputs.json").write_text(json.dumps({"source_patches": entries}))
            self.assertEqual(entries, self.apply(source, recipe))
            expected = tomllib.loads(SECURITY_LOCK)
            for package in expected["package"]:
                if package["name"] in versions:
                    package["version"], package["checksum"] = versions[package["name"]]
            self.assertEqual(expected, tomllib.loads((source / "Cargo.lock").read_text()))
            self.assertEqual(["Cargo.lock"], sorted(p.name for p in source.iterdir()))

    def apply(self, source, recipe):
        path = Path(__file__).with_name("source_patches.py")
        self.assertTrue(path.exists(), "Verified source patch application is missing")
        spec = importlib.util.spec_from_file_location("source_patches", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.apply_patches(source, recipe)

    def fixture(self, directory):
        source, recipe = Path(directory) / "source", Path(directory) / "recipe"
        source.mkdir()
        (recipe / "patches").mkdir(parents=True)
        (source / "message").write_text("old\n")
        (recipe / "patches/fix.patch").write_text(PATCH)
        manifest = [{"file": "patches/fix.patch",
                     "sha256": hashlib.sha256(PATCH.encode()).hexdigest()}]
        (recipe / "inputs.json").write_text(json.dumps({"source_patches": manifest}))
        return source, recipe, manifest

    def test_records_identity_of_successfully_applied_patch(self):
        with tempfile.TemporaryDirectory() as directory:
            source, recipe, manifest = self.fixture(directory)
            self.assertEqual(manifest, self.apply(source, recipe))
            self.assertEqual("new\n", (source / "message").read_text())

    def test_ordered_overlapping_patches_apply_in_manifest_order(self):
        with tempfile.TemporaryDirectory() as directory:
            source, recipe, manifest = self.fixture(directory)
            second = PATCH.replace("-old\n+new\n", "-new\n+newer\n")
            (recipe / "patches/second.patch").write_text(second)
            manifest.append({
                "file": "patches/second.patch",
                "sha256": hashlib.sha256(second.encode()).hexdigest(),
            })
            (recipe / "inputs.json").write_text(json.dumps({"source_patches": manifest}))
            try:
                applied = self.apply(source, recipe)
            except ValueError as error:
                self.fail(f"Ordered valid patches were rejected: {error}")
            self.assertEqual(manifest, applied)
            self.assertEqual("newer\n", (source / "message").read_text())

    def test_later_patch_preflight_failure_preserves_entire_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source, recipe, manifest = self.fixture(directory)
            second = PATCH.replace("-old\n+new\n", "-absent\n+newer\n")
            (recipe / "patches/second.patch").write_text(second)
            manifest.append({
                "file": "patches/second.patch",
                "sha256": hashlib.sha256(second.encode()).hexdigest(),
            })
            (recipe / "inputs.json").write_text(json.dumps({"source_patches": manifest}))
            with self.assertRaises(ValueError):
                self.apply(source, recipe)
            self.assertEqual("old\n", (source / "message").read_text())

    def test_tampered_patch_is_rejected_before_source_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            source, recipe, _ = self.fixture(directory)
            (recipe / "patches/fix.patch").write_text(PATCH.replace("+new", "+bad"))
            with self.assertRaises(ValueError):
                self.apply(source, recipe)
            self.assertEqual("old\n", (source / "message").read_text())

    def test_inapplicable_patch_is_not_reported_as_applied(self):
        with tempfile.TemporaryDirectory() as directory:
            source, recipe, _ = self.fixture(directory)
            (source / "message").write_text("different\n")
            with self.assertRaises(ValueError):
                self.apply(source, recipe)
            self.assertEqual("different\n", (source / "message").read_text())

    def test_patch_path_cannot_escape_recipe(self):
        with tempfile.TemporaryDirectory() as directory:
            source, recipe, manifest = self.fixture(directory)
            manifest[0]["file"] = "../outside.patch"
            (recipe / "inputs.json").write_text(json.dumps({"source_patches": manifest}))
            with self.assertRaises(ValueError):
                self.apply(source, recipe)
            self.assertEqual("old\n", (source / "message").read_text())


if __name__ == "__main__":
    unittest.main()
