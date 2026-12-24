import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import audit
from evaluation import run
from tools import build


class Benchmark(unittest.TestCase):
    def test_archive(self):
        s = audit.summarize(audit.read_rows())
        self.assertEqual(s, audit.load(audit.DATA / "expected.json"))
        self.assertEqual((s["wins"], s["steps"], s["turns"]), (1982, 353754, 41906))
        self.assertEqual(s["failures_at_step_cap"], 18)
        self.assertEqual(s["wins_by_turn_60"], s["wins"])

    def test_boundaries(self):
        self.assertEqual(audit.case(1), dict(suite="libero_spatial", task_id=0, trial_id=0))
        self.assertEqual(audit.case(2000), dict(suite="libero_10", task_id=9, trial_id=49))
        for i in (0, 2001, True, 1.2):
            with self.assertRaises(ValueError):
                audit.case(i)

    def test_duplicate_or_missing(self):
        lines = (audit.DATA / "episodes.jsonl").read_text("utf-8").splitlines()
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "test.jsonl"
            for invalid in (lines[:-1], lines[:-1] + lines[:1]):
                f.write_text("\n".join(invalid), encoding="utf-8")
                with self.assertRaises(ValueError):
                    audit.read_rows(f)

    def test_invalid_metrics(self):
        row = audit.read_rows()[0]
        for bad in [dict(success=1), dict(trial_id=1), dict(end_reason="budget"),
                    dict(executed_steps=221), dict(parse_ok_turns=1),
                    dict(seconds=float("nan")), dict(turn_latencies_ms=[-1]*row["num_turns"])]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audit.validate(row | bad)

    def test_replay_and_extension(self):
        audit.check_extensions()
        run.ensure_sources()
        self.assertEqual(build.payload(), (audit.ROOT / "docs/data.js").read_text("utf-8"))

    def test_csv_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "episodes.csv"
            audit.export_csv(audit.read_rows()[:2], dst)
            self.assertEqual(len(dst.read_text("utf-8-sig").splitlines()), 3)
            with self.assertRaises(FileExistsError):
                audit.export_csv([], dst)

    def test_resume_does_not_erase_failure(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            row = audit.read_rows()[69]
            self.assertFalse(row["success"])
            (p / "0070").mkdir()
            (p / "0070/counted.json").write_text(json.dumps(row), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run.evaluate(None, None, p, p, 70), row)

    def test_plan_does_not_call_simulator(self):
        with patch.object(run, "evaluator") as start, patch("sys.argv", ["run.py", "--count", "2000"]):
            with redirect_stdout(io.StringIO()):
                run.main()
            start.assert_not_called()


if __name__ == "__main__":
    unittest.main()
