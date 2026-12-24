"""Build the GitHub Pages payload or one self-contained, offline HTML document."""
import argparse
import base64
import json
import sys
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from audit import DATA, SUITES, LABELS, check_extensions, load, read_rows, summarize  # noqa: E402

WEB = ROOT / "docs"


def payload():
    rows = read_rows()
    stats = summarize(rows)
    if stats != load(DATA / "expected.json"):
        raise ValueError("unexpected data")
    check_extensions()
    flat = [[r["index"], SUITES.index(r["suite"]), r["task_id"], r["trial_id"], r["success"],
             r["end_reason"], r["num_turns"], r["executed_steps"],
             round(statistics.mean(r["turn_latencies_ms"]), 2)] for r in rows]
    tasks = load(DATA / "tasks.json")
    labels = [[tasks[f"{s}/{k}"]["zh"] for k in range(10)] for s in SUITES]
    result = dict(stats=stats, labels=LABELS, tasks=labels, rows=flat, turns=load(DATA / "replay.json"))
    return "const BENCH = " + json.dumps(result, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c") + ";\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="single-file HTML output")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = payload()
    dest = WEB / "data.js"
    if args.check:
        if dest.read_text("utf-8") != content:
            raise SystemExit("stale data.js")
    else:
        dest.write_bytes(content.encode("utf-8"))
    if args.offline:
        html = (WEB / "index.html").read_text("utf-8")
        css = (WEB / "style.css").read_text("utf-8")
        js = (WEB / "app.js").read_text("utf-8")
        images = {"frames/" + f.name: "data:image/png;base64," + base64.b64encode(f.read_bytes()).decode()
                  for f in sorted((WEB / "frames").glob("*.png"))}
        html = html.replace('<link rel="stylesheet" href="style.css">', "<style>" + css + "</style>")
        html = html.replace('<script src="data.js"></script>', "<script>" + content +
                            "BENCH.images=" + json.dumps(images) + ";</script>")
        html = html.replace('<script src="app.js"></script>', "<script>" + js + "</script>")
        args.offline.write_bytes(html.encode("utf-8"))
    print("Verified web data | 2,000 trials and 15 paired observations")


if __name__ == "__main__":
    main()
