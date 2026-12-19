"""Capture real tool output, exit status and the exact scanned lockfiles."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys


def execute_json(command, cwd=None):
    result = subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)
    try:
        data = json.loads(result.stdout)
    except ValueError as error:
        raise ValueError(f"{command[0]} did not produce JSON (exit {result.returncode})") from error
    if not isinstance(data, dict):
        raise ValueError("Expected an audit JSON object")
    return result.returncode, data


def parse_json_lines(text):
    values = [json.loads(line) for line in text.splitlines() if line.strip()]
    if any(not isinstance(value, dict) for value in values):
        raise ValueError("Expected JSON diagnostic objects")
    return values


def main():
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=True)
    source = Path("/src")
    commit = Path("/pilot/source-ref.txt").read_text().strip()
    locks = {
        "cargo": source / "Cargo.lock",
        "npm_root": source / "package-lock.json",
        "npm_ui": source / "crates/ruphish-ui/web/package-lock.json",
    }
    hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in locks.items()}
    bundle = {
        "schema": 1, "source_commit": commit, "published": False,
        "source_patches": json.loads(Path("/pilot/source-patches.json").read_text()),
        "lock_sha256": hashes, "reports": {},
    }
    metadata_status, metadata = execute_json(
        ["cargo", "metadata", "--locked", "--offline", "--format-version", "1"], source
    )
    version = subprocess.run(["cargo", "deny", "--version"], text=True,
                             capture_output=True, check=True).stdout.strip()
    cargo = subprocess.run(
        ["cargo", "deny", "--format", "json", "check", "advisories"],
        cwd=source, text=True, capture_output=True, check=False,
    )
    (output / "cargo-deny.stdout").write_text(cargo.stdout)
    (output / "cargo-deny.jsonl").write_text(cargo.stderr)
    bundle["reports"]["cargo"] = {
        "source_commit": commit, "lock_sha256": hashes["cargo"],
        "exit_code": cargo.returncode if metadata_status == 0 else metadata_status,
        "tool_version": version, "packages": len(metadata.get("packages", [])),
        "diagnostics": parse_json_lines(cargo.stderr),
        "stdout": cargo.stdout,
    }
    for name, cwd in (("npm_root", source), ("npm_ui", source / "crates/ruphish-ui/web")):
        status, data = execute_json(["npm", "audit", "--json"], cwd)
        (output / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n")
        bundle["reports"][name] = {
            "source_commit": commit, "lock_sha256": hashes[name],
            "exit_code": status, "data": data,
        }
    (output / "source-reports.json").write_text(json.dumps(bundle, indent=2) + "\n")


if __name__ == "__main__":
    main()
