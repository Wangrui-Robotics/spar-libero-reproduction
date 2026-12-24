"""Rebuild the LIBERO scorecard from trial-level observations, without a GPU."""
import argparse
import csv
import json
import math
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SUITES = ("libero_spatial", "libero_object", "libero_goal", "libero_10")
LABELS = ("Spatial", "Object", "Goal", "Long")
CAPS = dict(zip(SUITES, (220, 280, 300, 520)))
PAPER = (500, 500, 499, 492)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def case(number):
    if type(number) is not int or not 1 <= number <= 2000:
        raise ValueError("episode index must be 1..2000")
    group, i = divmod(number - 1, 500)
    task, trial = divmod(i, 50)
    return {"suite": SUITES[group], "task_id": task, "trial_id": trial}


def positive_number(v):
    return type(v) in (int, float) and math.isfinite(v) and v >= 0


def validate(row):
    i = row["index"]
    for key, expected in case(i).items():
        if type(row[key]) is not type(expected) or row[key] != expected:
            raise ValueError(f"#{i}: unexpected {key}")
    turns, steps = row["num_turns"], row["executed_steps"]
    ms = row["turn_latencies_ms"]
    if (type(turns) is not int or type(row["parse_ok_turns"]) is not int
            or not isinstance(ms, list) or not 0 < turns == row["parse_ok_turns"] == len(ms)
            or not all(map(positive_number, ms))):
        raise ValueError(f"#{i}: invalid turns, parse count or latency")
    if (type(steps) is not int or not 0 < steps <= CAPS[row["suite"]]
            or not positive_number(row["seconds"]) or row["seconds"] == 0):
        raise ValueError(f"#{i}: invalid physics steps or duration")
    if (type(row["success"]) is not bool or row["success"] != (row["end_reason"] == "success")
            or not isinstance(row["end_reason"], str) or not row["end_reason"]):
        raise ValueError(f"#{i}: inconsistent outcome")


def read_rows(file=DATA / "episodes.jsonl"):
    rows = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
    for row in rows:
        validate(row)
    if sorted(r["index"] for r in rows) != list(range(1, 2001)):
        raise ValueError("expected exactly one result for each of the 2,000 trials")
    return sorted(rows, key=lambda r: r["index"])


def summarize(rows):
    times = [t for r in rows for t in r["turn_latencies_ms"]]
    warm = [t for r in rows for t in r["turn_latencies_ms"][1:]]
    good = [r for r in rows if r["success"]]
    bad = [r for r in rows if not r["success"]]
    suites = {}
    for key, label, paper in zip(SUITES, LABELS, PAPER):
        sub = [r for r in rows if r["suite"] == key]
        n = sum(r["success"] for r in sub)
        suites[label] = {"wins": n, "n": len(sub), "pct": n / 5,
                         "paper": paper, "gap_pp": (n - paper) / 5}
    return {
        "episodes": len(rows), "wins": len(good), "success_pct": len(good) / 20,
        "delta_pp": (len(good) - sum(PAPER)) / 20, "suites": suites,
        "failures": dict(Counter(r["end_reason"] for r in bad)),
        "failures_at_step_cap": sum(r["executed_steps"] == CAPS[r["suite"]] for r in bad),
        "perfect_tasks": 40 - len({(r["suite"], r["task_id"]) for r in bad}),
        "turns": len(times), "parsed": sum(r["parse_ok_turns"] for r in rows),
        "steps": sum(r["executed_steps"] for r in rows),
        "episode_seconds": round(math.fsum(r["seconds"] for r in rows), 3),
        "mean_ms": round(statistics.mean(times), 2),
        "warm_median_ms": round(statistics.median(warm), 2) if warm else None,
        "turns_over_60_ids": [r["index"] for r in rows if r["num_turns"] > 60],
        "wins_by_turn_60": sum(r["num_turns"] <= 60 for r in good),
        "max_success_turns": max((r["num_turns"] for r in good), default=0)
    }


def check_extensions():
    demo = load(DATA / "replay.json")
    if ([x["turn"] for x in demo] != list(range(15)) or not demo[-1]["success"]
            or sum(x["executed"] for x in demo) != 119):
        raise ValueError("incomplete separate replay")
    for r in demo:
        for cam in ("agentview", "wrist"):
            path = ROOT / "docs" / "frames" / f"{r['turn']:02}_{cam}.png"
            if not path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError(f"bad frame {path.name}")
    sim = load(DATA / "adapter.json")
    if (not sim["simulation_only"] or sim["model_calls"] or sim["device_writes"]
            or len(sim["samples"]) != 34 or len(sim["rejections"]) != 20
            or any(e["accepted"] is not False for e in sim["rejections"])):
        raise ValueError("inconsistent simulation scope")
    for row in sim["samples"]:
        if row["accepted"] is not True:
            raise ValueError("unexpected rejection")
        for i, key in enumerate("xyz"):
            target = row["start_mm"][i] + 10 * row["action"]["arm"][key]
            if not math.isclose(target, row["target_mm"][i], abs_tol=1e-5):
                raise ValueError(f"{row['id']}: cm to mm conversion")


def export_csv(rows, path):
    tasks = load(DATA / "tasks.json")
    fields = ["index", "suite", "task_id", "trial_id", "success", "end_reason",
              "num_turns", "parse_ok_turns", "executed_steps", "seconds"]
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(fields + ["task_zh", "mean_latency_ms"])
        for row in rows:
            task = tasks[f"{row['suite']}/{row['task_id']}"]
            writer.writerow([row[k] for k in fields] + [
                task["zh"], round(statistics.mean(row["turn_latencies_ms"]), 2)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="write a new CSV without overwriting an existing file")
    parser.add_argument("--json", action="store_true", help="print machine-readable metrics")
    args = parser.parse_args()
    trials = read_rows()
    result = summarize(trials)
    check_extensions()
    if result != load(DATA / "expected.json"):
        raise SystemExit("metrics differ from the reference snapshot")
    if args.csv:
        export_csv(trials, args.csv)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"SPAR-9B Fast | LIBERO: {result['wins']}/2000 ({result['success_pct']:.2f}%)")
        for name, s in result["suites"].items():
            print(f"  {name:<10}{s['wins']}/500   {s['pct']:6.2f}%  paper gap {s['gap_pp']:+.2f} pp")
        print("Unsuccessful:", result["failures"])
        print(f"Turns: {result['turns']:,}  Steps: {result['steps']:,}  Warm p50: {result['warm_median_ms']} ms")
        print("PASS | trial coverage, score, replay records and offline adapter coordinates")
