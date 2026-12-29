#!/usr/bin/env python3
"""Tests for the Pi Roam Next Steps harness and install.sh pi-roam flow."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PI_ROAM_DIR = REPO_ROOT / "harnesses" / "pi-roam"
INSTALL_SH = REPO_ROOT / "install.sh"


class TestPiRoamHarness(unittest.TestCase):
    def test_manifests_and_required_files(self) -> None:
        required = [
            "plugin.json",
            "package.json",
            "tsconfig.json",
            "plugin.ts",
            "contract.ts",
            "normalize.ts",
            "own.ts",
            "messages.ts",
            "worker.ts",
            "web.tsx",
            "next-steps.module.css",
            "README.md",
            "test/normalize.test.ts",
        ]
        for rel in required:
            self.assertTrue((PI_ROAM_DIR / rel).is_file(), f"Missing file: {rel}")

        plugin_json = json.loads((PI_ROAM_DIR / "plugin.json").read_text(encoding="utf-8"))
        package_json = json.loads((PI_ROAM_DIR / "package.json").read_text(encoding="utf-8"))
        tsconfig_json = json.loads((PI_ROAM_DIR / "tsconfig.json").read_text(encoding="utf-8"))

        self.assertEqual(plugin_json["name"], "lshaofan.next-steps")
        self.assertEqual(plugin_json["version"], package_json["version"])
        self.assertEqual(package_json["type"], "module")
        self.assertIn("./contract", package_json["exports"])
        self.assertIn("@earendil-works/pi-roam", package_json["peerDependencies"])
        self.assertEqual(tsconfig_json["extends"], "@earendil-works/pi-roam/tsconfig.plugin.json")
        for req in ("pi.harness", "pi.sessions", "pi.transcript"):
            self.assertIn(req, plugin_json["requires"])

        first_heading = (PI_ROAM_DIR / "README.md").read_text(encoding="utf-8").splitlines()[0].strip()
        self.assertEqual(first_heading, f"# {plugin_json['title']}")

    def test_worker_and_web_wiring(self) -> None:
        worker_src = (PI_ROAM_DIR / "worker.ts").read_text(encoding="utf-8")
        web_src = (PI_ROAM_DIR / "web.tsx").read_text(encoding="utf-8")
        css_src = (PI_ROAM_DIR / "next-steps.module.css").read_text(encoding="utf-8")

        self.assertIn("admitBySessionAccess(NextStepsFeed)", worker_src)
        self.assertIn("hook(GenerationTask", worker_src)
        self.assertIn("beforeRequest", worker_src)
        self.assertIn("control: { terminate: true }", worker_src)
        self.assertIn("scope: \"conversation\"", worker_src)

        self.assertIn("composerPart(", web_src)
        self.assertIn("toolCard(", web_src)
        self.assertIn("AgentConversation", web_src)
        self.assertIn("insert(item.prompt)", web_src)
        self.assertIn("focus()", web_src)
        self.assertIn("order: -1", css_src)

    def test_install_sh_pi_roam_copy_and_link(self) -> None:
        help_res = subprocess.run(
            ["bash", str(INSTALL_SH), "--help"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("pi-roam", help_res.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PI_ROAM_PLUGINS_DIR": tmp}
            # Copy install
            subprocess.run(
                ["bash", str(INSTALL_SH), "pi-roam"],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            dest = Path(tmp) / "next-steps"
            self.assertTrue(dest.is_dir())
            self.assertFalse(dest.is_symlink())
            self.assertTrue((dest / "plugin.json").is_file())
            self.assertTrue((dest / "worker.ts").is_file())
            self.assertTrue((dest / "web.tsx").is_file())

            # Refuses overwrite without --force
            dup = subprocess.run(
                ["bash", str(INSTALL_SH), "pi-roam"],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(dup.returncode, 0)

            # Symlink install with --force
            subprocess.run(
                ["bash", str(INSTALL_SH), "pi-roam", "--link", "--force"],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertTrue(dest.is_symlink())
            self.assertEqual(dest.resolve(), PI_ROAM_DIR.resolve())


if __name__ == "__main__":
    unittest.main()
