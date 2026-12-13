import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import check_ashare_snapshots
import check_public_artifacts


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.data = self.root / "data"
        (self.data / "snapshots").mkdir(parents=True)
        self.dates = ["20261211", "20261210", "20261209"]
        for date in self.dates:
            self.save(f"data/snapshots/{date}.json", {"date": date})
        self.save("data/dashboard-meta.json", {"latestDate": self.dates[0], "dates": self.dates})
        self.save("run-manifest.json", {"latestDate": self.dates[0], "snapshotDates": self.dates, "snapshotCount": 3})

    def save(self, name, obj):
        (self.root / name).write_text(json.dumps(obj), encoding="utf-8")

    def test_backtest_cutoff(self):
        for date in self.dates[:2]:
            self.save("data/backtest.json", {"windows": {"full": {"span": {"to": date}}}})
            check_public_artifacts.validate(self.root)
        for date in [None, self.dates[-1], "20261212"]:
            with self.subTest(date=date), self.assertRaises(AssertionError):
                self.save("data/backtest.json", {"windows": {"full": {"span": {"to": date}}}})
                check_public_artifacts.validate(self.root)

    def test_missing_backtest(self):
        with self.assertRaisesRegex(AssertionError, "backtest.json missing"):
            check_public_artifacts.validate(self.root)

    def test_matching_but_impossible_date(self):
        check_ashare_snapshots.validate(self.data)
        self.save("data/snapshots/20261301.json", {"date": "20261301"})
        self.save("data/dashboard-meta.json", {"dates": ["20261301", *self.dates]})
        with self.assertRaises(ValueError):
            check_ashare_snapshots.validate(self.data)
