"""Run the complete, frozen independent perft cohort."""
import argparse
import json
import subprocess
import time
from pathlib import Path

POSITION_COUNT = 20
ROOT = Path(__file__).resolve().parents[1]


def validate_fixture(data):
    if not isinstance(data, dict) or not isinstance(data.get("positions"), list):
        raise ValueError("perft fixture requires a position list")
    rows = data["positions"]
    if len(rows) != POSITION_COUNT:
        raise ValueError(f"expected {POSITION_COUNT} frozen perft positions")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", "fen", "depth", "nodes", "chess960"}:
            raise ValueError("invalid perft row fields")
        identity = row["id"]
        if not isinstance(identity, str) or not identity.strip() or identity in seen:
            raise ValueError("perft row identifiers must be unique and nonempty")
        if not isinstance(row["fen"], str) or not row["fen"].strip() or type(row["chess960"]) is not bool:
            raise ValueError("invalid perft position or variant")
        if type(row["depth"]) is not int or row["depth"] < 1 or type(row["nodes"]) is not int or row["nodes"] < 0:
            raise ValueError("invalid perft depth or expected count")
        seen.add(identity)
    return rows


def verify_positions(engine, data):
    rows = validate_fixture(data)
    start = time.monotonic()
    checked = 0
    for row in rows:
        command = [engine, "--perft", str(row["depth"]), row["fen"]]
        if row["chess960"]:
            command.append("960")
        result = subprocess.run(command, capture_output=True, text=True, timeout=60, check=True)
        if int(result.stdout) != row["nodes"]:
            raise ValueError(f"perft mismatch {row['id']}: {result.stdout} != {row['nodes']}")
        checked += 1
    return {"positions": checked, "status": "passed", "seconds": time.monotonic() - start}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", default="build/caissa")
    parser.add_argument("--fixture", type=Path, default=ROOT/"config/perft.json")
    args = parser.parse_args(argv)
    try:
        report = verify_positions(args.engine, json.loads(args.fixture.read_text()))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"perft verification failed: {error}\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
