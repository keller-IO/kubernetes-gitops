"""Verify patches against their recorded identity before modifying source."""

import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

PATCH = """diff --git a/message b/message
--- a/message
+++ b/message
@@ -1 +1 @@
-old
+new
"""


class SourcePatchTests(unittest.TestCase):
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
