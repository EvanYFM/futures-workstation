"""Verify that the A-share and US dashboards can load their dated snapshots."""
from datetime import datetime
import json
from pathlib import Path


def validate(data_dir):
    meta = json.loads((data_dir / "dashboard-meta.json").read_text(encoding="utf-8"))
    files = sorted((data_dir / "snapshots").glob("*.json"), reverse=True)
    if not files or meta["dates"] != [path.stem for path in files]:
        raise ValueError(f"{data_dir}: dates must list every snapshot once, newest first")
    for path in files:
        if len(path.stem) != 8 or not path.stem.isascii() or not path.stem.isdigit():
            raise ValueError(f"Expected YYYYMMDD: {path}")
        datetime.strptime(path.stem, "%Y%m%d")
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        if snapshot.get("date") != path.stem:
            raise ValueError(f"Snapshot date differs from filename: {path}")


if __name__ == "__main__":
    for site in ("a-share", "us-market"):
        validate(Path(__file__).resolve().parent / site / "data")
