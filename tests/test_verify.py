#!/usr/bin/env python3
"""Tests for the offline qsg-verify CLI."""

from __future__ import annotations

import hashlib
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_CLI = ROOT / "qsg-verify.py"
SH_CLI = ROOT / "qsg-verify.sh"
RELEASE_ZIP = Path("/workspace/qsg-watchdog-v1/export/QSG-Watchdog-v1.0.1.zip")
RELEASE_SHA256 = "763e7ceb8b167af0b733132867a86fa98f959e770d14220912cef76930484a6a"


def load_module():
    spec = importlib.util.spec_from_file_location("qsg_verify", PY_CLI)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


qsg_verify = load_module()


def run_cli(script: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, str(script), *args] if script.suffix == ".py" else [str(script), *args]
    return subprocess.run(command, capture_output=True, text=True, check=False)


class VerifyCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.good = self.dir / "release.bin"
        self.good.write_bytes(b"quorum seal release bytes\n")
        self.good_hash = hashlib.sha256(self.good.read_bytes()).hexdigest()
        self.other = self.dir / "notes.txt"
        self.other.write_bytes(b"second artifact\n")
        self.other_hash = hashlib.sha256(self.other.read_bytes()).hexdigest()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_checksums(self, name: str, lines: list[str]) -> Path:
        path = self.dir / name
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def test_valid_single_file_hash(self) -> None:
        for script in (PY_CLI, SH_CLI):
            with self.subTest(script=script.name):
                result = run_cli(script, ["--file", str(self.good), "--sha256", self.good_hash])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("VERIFIED", result.stdout)

    def test_mismatched_single_file_hash(self) -> None:
        wrong = "0" * 64
        for script in (PY_CLI, SH_CLI):
            with self.subTest(script=script.name):
                result = run_cli(script, ["--file", str(self.good), "--sha256", wrong])
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("MISMATCH", result.stdout)

    def test_valid_checksums_batch(self) -> None:
        checksums = self.write_checksums(
            "CHECKSUMS.txt",
            [
                "# release checksums",
                f"{self.good_hash}  release.bin",
                f"{self.other_hash}  notes.txt",
            ],
        )
        for script in (PY_CLI, SH_CLI):
            with self.subTest(script=script.name):
                result = run_cli(script, ["--checksums", str(checksums)])
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("VERIFIED  release.bin", result.stdout)
                self.assertIn("VERIFIED  notes.txt", result.stdout)
                self.assertIn("RESULT    VERIFIED", result.stdout)

    def test_tampered_checksums_batch(self) -> None:
        checksums = self.write_checksums(
            "SHA256SUMS.txt",
            [
                f"{self.good_hash}  release.bin",
                f"{'f' * 64}  notes.txt",
            ],
        )
        for script in (PY_CLI, SH_CLI):
            with self.subTest(script=script.name):
                result = run_cli(script, ["--checksums", str(checksums), "--base-dir", str(self.dir)])
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("MISMATCH  notes.txt", result.stdout)
                self.assertIn("RESULT    MISMATCH", result.stdout)

    def test_missing_file(self) -> None:
        missing = self.dir / "absent.bin"
        for script in (PY_CLI, SH_CLI):
            with self.subTest(script=script.name, mode="single"):
                result = run_cli(script, ["--file", str(missing), "--sha256", self.good_hash])
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("MISSING", result.stdout)

        checksums = self.write_checksums(
            "CHECKSUMS.txt",
            [f"{self.good_hash}  absent.bin"],
        )
        for script in (PY_CLI, SH_CLI):
            with self.subTest(script=script.name, mode="batch"):
                result = run_cli(script, ["--checksums", str(checksums)])
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("MISSING   absent.bin", result.stdout)

    def test_malformed_hash(self) -> None:
        for script in (PY_CLI, SH_CLI):
            with self.subTest(script=script.name, mode="single"):
                result = run_cli(script, ["--file", str(self.good), "--sha256", "not-a-sha256"])
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

        checksums = self.write_checksums("CHECKSUMS.txt", ["xyz  release.bin"])
        for script in (PY_CLI, SH_CLI):
            with self.subTest(script=script.name, mode="batch"):
                result = run_cli(script, ["--checksums", str(checksums)])
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_compare_digest_is_used(self) -> None:
        source = PY_CLI.read_text(encoding="utf-8")
        self.assertIn("hmac.compare_digest", source)
        self.assertTrue(qsg_verify.digests_equal(self.good_hash, self.good_hash))
        self.assertFalse(qsg_verify.digests_equal(self.good_hash, "a" * 64))

    def test_uppercase_digest_is_accepted(self) -> None:
        for script in (PY_CLI, SH_CLI):
            with self.subTest(script=script.name):
                result = run_cli(script, ["--file", str(self.good), "--sha256", self.good_hash.upper()])
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("VERIFIED", result.stdout)

    @unittest.skipUnless(RELEASE_ZIP.is_file(), "release zip is not present")
    def test_release_zip_integration(self) -> None:
        actual = hashlib.sha256(RELEASE_ZIP.read_bytes()).hexdigest()
        self.assertEqual(actual, RELEASE_SHA256)
        for script in (PY_CLI, SH_CLI):
            with self.subTest(script=script.name):
                result = run_cli(
                    script,
                    ["--file", str(RELEASE_ZIP), "--sha256", RELEASE_SHA256],
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("VERIFIED", result.stdout)


if __name__ == "__main__":
    unittest.main()
