import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "verify_release_source.py"
SOURCE = "70d3738a51153554a74984779b5e4b2bbb13cd5d"
OTHER = "b" * 40


class ReleaseSourceTest(unittest.TestCase):
    def check(self, entries, expected=SOURCE, digest=None):
        with tempfile.TemporaryDirectory() as temp:
            artifact = Path(temp) / "caissa-test.tar.gz"
            with tarfile.open(artifact, "w:gz") as archive:
                for name, contents in entries:
                    member = tarfile.TarInfo(name)
                    if contents is None:
                        member.type = tarfile.SYMTYPE
                        member.linkname = "other-file"
                        archive.addfile(member)
                    else:
                        member.size = len(contents)
                        archive.addfile(member, io.BytesIO(contents))
            command = [sys.executable, str(SCRIPT), str(artifact), "--expected-commit", expected]
            if digest is not None:
                trusted = hashlib.sha256(artifact.read_bytes()).hexdigest() if digest == "actual" else digest
                command.extend(["--expected-sha256", trusted])
            return subprocess.run(
                command,
                cwd=temp,
                capture_output=True,
                text=True,
                check=False,
            )

    def test_accepts_legacy_preview_and_formal_archive(self):
        for entries in (
            [("caissa-platform/SOURCE_COMMIT", (SOURCE + "\n").encode())],
            [("caissa/RELEASE.json", json.dumps({"source_commit": SOURCE}).encode())],
        ):
            with self.subTest(entries=entries):
                result = self.check(entries)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(SOURCE, result.stdout)

    def test_archive_digest_and_source_identity_are_both_required(self):
        entries = [("caissa-platform/SOURCE_COMMIT", (SOURCE + "\n").encode())]
        valid = self.check(entries, digest="actual")
        self.assertEqual(valid.returncode, 0, valid.stderr)
        wrong_bytes = self.check(entries, digest="0" * 64)
        self.assertEqual(wrong_bytes.returncode, 2)
        self.assertIn("archive SHA-256", wrong_bytes.stderr)
        self.assertEqual(wrong_bytes.stdout, "")
        wrong_source = self.check(entries, expected=OTHER, digest="actual")
        self.assertEqual(wrong_source.returncode, 2)
        self.assertIn("declares", wrong_source.stderr)
        bad_digest = self.check(entries, digest="not-a-digest")
        self.assertEqual(bad_digest.returncode, 2)
        self.assertIn("full lowercase SHA-256", bad_digest.stderr)

    def test_mismatch_is_not_reported_as_a_verified_release(self):
        result = self.check([("caissa-platform/SOURCE_COMMIT", SOURCE.encode())], expected=OTHER)
        self.assertEqual(result.returncode, 2)
        self.assertIn(f"declares {SOURCE}; expected {OTHER}", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_rejects_duplicate_or_untrustworthy_metadata(self):
        source = ("caissa/SOURCE_COMMIT", SOURCE.encode())
        cases = [
            ([source, source], "duplicate metadata"),
            ([("caissa/SOURCE_COMMIT", None)], "small regular file"),
            ([("../SOURCE_COMMIT", SOURCE.encode())], "invalid metadata path"),
            ([("caissa/RELEASE.json", b"[]")], "invalid source revision"),
            ([("caissa/SOURCE_COMMIT", b"x" * 65537)], "small regular file"),
            ([], "has no SOURCE_COMMIT or RELEASE.json"),
            ([source, ("caissa/RELEASE.json", json.dumps({"source_commit": OTHER}).encode())],
             "declares"),
        ]
        for entries, message in cases:
            with self.subTest(message=message):
                result = self.check(entries)
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)


if __name__ == "__main__":
    unittest.main()
