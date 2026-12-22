"""Exercise early safety checks without fetching sources or starting containers."""

from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/ops/build-ruphish-pilot.sh"


class BuildRunnerTests(unittest.TestCase):
    def test_build_passes_approved_glibc_revision_to_container_recipe(self):
        # Exercise the real runner up to its first container boundary. Git
        # fetch/apply and mount discovery are isolated external setup here;
        # patch replay and the real tmpfs guard have their own regressions.
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            bin_directory = directory / "bin"
            bin_directory.mkdir()
            for name in (
                "bash", "dirname", "mkdir", "realpath", "mktemp", "cat",
                "rm", "jq", "find", "cp", "python3",
            ):
                (bin_directory / name).symlink_to(shutil.which(name))
            bash = shutil.which("bash")
            scripts = {
                "findmnt": "printf 'ext4\\n'\n",
                "git": (
                    "if [[ \"$*\" == *'rev-parse HEAD'* ]]; then\n"
                    "  printf '9a78628196533f7e09301a16f8133f4e9b73b3ca\\n'\n"
                    "fi\n"
                ),
                "podman": "printf '%s\\0' \"$@\" > \"$ARG_LOG\"\nexit 78\n",
            }
            for name, body in scripts.items():
                path = bin_directory / name
                path.write_text(f"#!{bash}\nset -euo pipefail\n{body}")
                path.chmod(0o755)
            arguments = directory / "container-arguments"
            environment = dict(
                os.environ, PATH=str(bin_directory), ARG_LOG=str(arguments),
                PYTHONDONTWRITEBYTECODE="1",
            )
            result = subprocess.run(
                [bash, str(SCRIPT), str(directory / "evidence")],
                env=environment, capture_output=True, text=True, timeout=10,
                check=False,
            )
            self.assertEqual(78, result.returncode, result.stderr)
            args = arguments.read_bytes().decode().rstrip("\0").split("\0")
            self.assertEqual("build", args[0])
            self.assertIn("GLIBC_VERSION=2.44-r34", args)

    def run_script(self, directory, target):
        # A real shell/filesystem, but no git/podman available: safety checks
        # must reject the input before any source fetch or container command.
        bin_directory = Path(directory) / "bin"
        bin_directory.mkdir()
        for name in ("dirname", "mkdir", "realpath", "mktemp", "cat", "rm", "jq", "find", "findmnt"):
            executable = shutil.which(name)
            if executable:
                (bin_directory / name).symlink_to(executable)
        environment = dict(os.environ, PATH=str(bin_directory))
        return subprocess.run(
            [shutil.which("bash"), str(SCRIPT), str(target)],
            env=environment, capture_output=True, text=True, timeout=2, check=False,
        )

    def test_nonempty_destination_is_preserved_and_rejected_before_fetch(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "evidence"
            target.mkdir()
            evidence = target / "artifact.json"
            evidence.write_text('{"previous_success": true}\n')
            try:
                result = self.run_script(directory, target)
            except subprocess.TimeoutExpired:
                self.fail("Existing evidence was not rejected before source fetch")
            self.assertNotEqual(0, result.returncode)
            self.assertIn("Destination must be empty", result.stderr)
            self.assertEqual('{"previous_success": true}\n', evidence.read_text())

    def test_symbolic_link_destination_is_rejected_without_touching_target(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "evidence"
            target.mkdir()
            link = Path(directory) / "link"
            link.symlink_to(target, target_is_directory=True)
            try:
                result = self.run_script(directory, link)
            except subprocess.TimeoutExpired:
                self.fail("Symlink destination was not rejected before source fetch")
            self.assertNotEqual(0, result.returncode)
            self.assertIn("Destination must not be a symlink", result.stderr)
            self.assertEqual([], list(target.iterdir()))

    def test_tmpfs_destination_is_rejected_before_fetch(self):
        shm = Path("/dev/shm")
        found = subprocess.run(["findmnt", "-no", "FSTYPE", "-T", str(shm)],
                               capture_output=True, text=True, check=False)
        if found.stdout.strip() != "tmpfs":
            self.skipTest("no tmpfs at /dev/shm")
        with tempfile.TemporaryDirectory() as directory, \
                tempfile.TemporaryDirectory(dir=shm) as target:
            try:
                result = self.run_script(directory, target)
            except subprocess.TimeoutExpired:
                self.fail("tmpfs destination was not rejected before source fetch")
            self.assertNotEqual(0, result.returncode)
            self.assertIn("Destination is tmpfs", result.stderr)


if __name__ == "__main__":
    unittest.main()
