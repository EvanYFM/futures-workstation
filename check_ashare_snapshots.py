"""Verify that the A-share dashboard can load the dated snapshots in its index."""
import json
from pathlib import Path


def validate(data_dir):
    meta = json.loads((data_dir / "dashboard-meta.json").read_text(encoding="utf-8"))
    files = sorted((data_dir / "snapshots").glob("*.json"), reverse=True)
    if not files or meta["dates"] != [path.stem for path in files]:
        raise ValueError("A-share dates must list every snapshot once, newest first")
    for path in files:
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        if snapshot.get("date") != path.stem:
            raise ValueError(f"A-share snapshot date differs from filename: {path}")


if __name__ == "__main__":
    validate(Path(__file__).resolve().parent / "a-share" / "data")
