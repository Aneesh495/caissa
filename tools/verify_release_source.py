"""Check the declared Caissa source revision in a downloaded tar archive."""

import argparse
import hashlib
import json
import re
import tarfile
from pathlib import Path, PurePosixPath

COMMIT = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
MANIFESTS = {"SOURCE_COMMIT", "RELEASE.json"}
MAX_METADATA = 64 * 1024


def declared_revisions(archive_path: Path) -> dict[str, str]:
    revisions: dict[str, str] = {}
    with tarfile.open(archive_path, "r:*") as archive:
        for entry in archive:
            path = PurePosixPath(entry.name)
            if path.name not in MANIFESTS:
                continue
            if path.is_absolute() or ".." in path.parts or len(path.parts) > 2:
                raise ValueError(f"invalid metadata path: {entry.name}")
            if path.name in revisions:
                raise ValueError(f"duplicate metadata: {path.name}")
            if not entry.isfile() or not 0 < entry.size <= MAX_METADATA:
                raise ValueError(f"metadata must be a small regular file: {path.name}")
            stream = archive.extractfile(entry)
            if stream is None:
                raise ValueError(f"unreadable metadata: {path.name}")
            with stream:
                data = stream.read(MAX_METADATA + 1).decode("utf-8")
            if path.name == "RELEASE.json":
                metadata = json.loads(data)
                value = metadata.get("source_commit") if isinstance(metadata, dict) else None
            else:
                value = data.strip()
            if not isinstance(value, str) or COMMIT.fullmatch(value) is None:
                raise ValueError(f"invalid source revision in {path.name}")
            revisions[path.name] = value
    if not revisions:
        raise ValueError("archive has no SOURCE_COMMIT or RELEASE.json")
    return revisions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--expected-commit", required=True, help="Trusted full source commit")
    parser.add_argument("--expected-sha256", help="Trusted SHA-256 of the complete archive")
    args = parser.parse_args()
    if COMMIT.fullmatch(args.expected_commit) is None:
        parser.error("--expected-commit must be a full lowercase Git SHA")
    if args.expected_sha256 is not None and SHA256.fullmatch(args.expected_sha256) is None:
        parser.error("--expected-sha256 must be a full lowercase SHA-256")
    try:
        if args.expected_sha256 is not None:
            with args.archive.open("rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            if actual != args.expected_sha256:
                raise ValueError(f"archive SHA-256 {actual}; expected {args.expected_sha256}")
        revisions = declared_revisions(args.archive)
        for name, revision in revisions.items():
            if revision != args.expected_commit:
                raise ValueError(f"{name} declares {revision}; expected {args.expected_commit}")
    except (OSError, ValueError, tarfile.TarError) as error:
        parser.error(str(error))
    print(f"Declared source matches {args.expected_commit} ({', '.join(sorted(revisions))})")


if __name__ == "__main__":
    main()
