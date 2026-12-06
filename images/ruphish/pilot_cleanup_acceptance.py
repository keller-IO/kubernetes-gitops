"""Explicit Podman integration test; not run by the lightweight CI discovery."""

import unittest
import uuid

from pilot_contract import LABEL, LocalLab


class InterruptedCreateCleanupTest(unittest.TestCase):
    def test_discovers_own_unregistered_volume_but_preserves_foreign_run(self):
        lab = LocalLab({})
        own = lab.name + "-interrupted-create"
        other = lab.name + "-other-run"
        try:
            lab.command(["volume", "create", "--label", f"{LABEL}={lab.run_id}", own])
            lab.command(["volume", "create", "--label", f"{LABEL}={uuid.uuid4().hex}", other])
            # Simulate SIGTERM after create succeeds but before registration.
            self.assertEqual([], lab.resources)
            lab.close()
            self.assertNotEqual(0, lab.command(["volume", "exists", own], check=False).returncode)
            self.assertEqual(0, lab.command(["volume", "exists", other], check=False).returncode)
        finally:
            # Only the two exact UUID-named fixtures created above are touched.
            for name in (own, other):
                if lab.command(["volume", "exists", name], check=False).returncode == 0:
                    lab.command(["volume", "rm", name])
            lab.directory.cleanup()


if __name__ == "__main__":
    unittest.main()
