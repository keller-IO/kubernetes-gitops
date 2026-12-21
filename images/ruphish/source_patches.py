"""Apply only the digest-pinned, explicitly approved source deviations."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def apply_patches(source, recipe):
    source, recipe = Path(source).resolve(), Path(recipe).resolve()
    manifest = json.loads((recipe / "inputs.json").read_text())["source_patches"]
    if not isinstance(manifest, list):
        raise ValueError("Invalid source patch manifest")
    paths = []
    for entry in manifest:
        path = (recipe / entry["file"]).resolve()
        if not path.is_relative_to(recipe / "patches"):
            raise ValueError("Patch path must be inside recipe/patches")
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"Source patch checksum mismatch: {path.name}")
        paths.append(str(path))
    if paths:
        def apply_ordered(directory):
            for path in paths:
                result = subprocess.run(
                    ["git", "-C", str(directory), "apply", path],
                    text=True, capture_output=True, check=False,
                )
                if result.returncode:
                    raise ValueError(
                        f"Cannot apply approved source patch: {result.stderr.strip()}")

        # A later patch may use lines added by an earlier patch. Check the
        # complete ordered stack away from the real source before modifying it.
        with tempfile.TemporaryDirectory(prefix="ruphish-patch-preflight-") as directory:
            trial = Path(directory) / "source"
            shutil.copytree(
                source, trial, symlinks=True,
                ignore=shutil.ignore_patterns(".git", "target", "node_modules"),
            )
            apply_ordered(trial)
            apply_ordered(source)
    return manifest


if __name__ == "__main__":
    print(json.dumps(apply_patches(*sys.argv[1:])))
