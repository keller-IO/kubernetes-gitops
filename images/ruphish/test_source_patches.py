"""Verify patches against their recorded identity before modifying source."""

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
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


class SourcePatchTests(unittest.TestCase):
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
