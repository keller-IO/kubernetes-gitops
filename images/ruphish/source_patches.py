"""Apply only the digest-pinned, explicitly approved source deviations."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys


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
        for args in (["--check"], []):
            result = subprocess.run(
                ["git", "-C", str(source), "apply", *args, *paths],
                text=True, capture_output=True, check=False,
            )
            if result.returncode:
                raise ValueError(f"Cannot apply approved source patch: {result.stderr.strip()}")
    return manifest


if __name__ == "__main__":
    print(json.dumps(apply_patches(*sys.argv[1:])))
