"""Physics replay of the independent 14-turn example. No policy or HTTP connection."""
import argparse
import tempfile
from pathlib import Path

from run import DATA, case, configure, ensure_sources, evaluator, load


def replay(libero):
    ensure_sources()
    with tempfile.TemporaryDirectory() as tmp:
        configure(libero, Path(tmp))
        _, cls = evaluator()
        demo = load(DATA / "replay.json")
        sim = cls(str(libero))
        total = 0
        try:
            start = sim.open_episode(**case(1))
            print("Recorded actions / simulation only:", start["instruction"])
            for row in demo[1:]:
                step = sim.step(row["action"])
                total += step["executed"]
                print(f"{row['turn']:2d}  {step['outcome']:8s}  {step['executed']:2d}  {total:3d}")
                for field in ("executed", "success", "outcome"):
                    if row[field] != step[field]:
                        raise RuntimeError(f"divergence at {row['turn']}: {field}, "
                                           f"expected {row[field]}, observed {step[field]}")
            if not step["success"] or total != 119:
                raise RuntimeError("unexpected terminal state")
            print("PASS | 14 recorded actions, 119 physics steps, task success")
        finally:
            sim.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--libero", type=Path, required=True)
    replay(parser.parse_args().libero.resolve())
