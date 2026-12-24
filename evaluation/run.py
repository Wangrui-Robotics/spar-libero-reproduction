"""Portable replay of the measured protocol. Default is an offline manifest preview."""
import argparse
import codecs
import hashlib
import json
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from audit import DATA, CAPS, case, load, validate  # noqa: E402

PROTOCOL = load(DATA / "protocol.json")
UPSTREAM = HERE / "upstream"


def ensure_sources():
    for name, expected in PROTOCOL["upstream_file_sha256_lf"].items():
        payload = (UPSTREAM / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(payload).hexdigest() != expected:
            raise ValueError(f"source mismatch: {name}")


def configure(libero, directory):
    lib = libero / "libero" / "libero"
    fields = dict(benchmark_root="", bddl_files="bddl_files", init_states="init_files", assets="assets")
    if not all((lib / folder).is_dir() for folder in fields.values()):
        raise ValueError("--libero must point to a full LIBERO checkout")
    cfg = directory / "cfg"
    (cfg / "datasets").mkdir(parents=True, exist_ok=True)
    paths = {k: (lib / v).as_posix() for k, v in fields.items()}
    paths["datasets"] = (cfg / "datasets").as_posix()
    (cfg / "config.yaml").write_text(json.dumps(paths), encoding="utf-8")
    os.environ.update(LIBERO_CONFIG_PATH=str(cfg), TORCH_FORCE_WEIGHTS_ONLY_LOAD="1",
                      OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    if sys.platform.startswith("linux"):
        os.environ.setdefault("MUJOCO_GL", "egl")
        os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
        os.environ.setdefault("EGL_PLATFORM", "device")
        os.environ.setdefault("PYNPUT_BACKEND", "dummy")


def evaluator():
    sys.path.insert(0, str(UPSTREAM))
    from examples.eval import eval_libero as ev
    import numpy as np
    import torch

    class LocalSim(ev.LocalLiberoSim):
        @contextmanager
        def _permissive_load(self):
            # Allow the NumPy types used in the pinned LIBERO initialization states.
            with torch.serialization.safe_globals([
                    np.core.multiarray._reconstruct, np.ndarray, np.dtype, codecs.encode,
                    type(np.dtype(np.float64)), type(np.dtype(np.float32))]):
                yield

    if LocalSim.SEED != 7 or any(ev.max_steps_for_suite(k) != v for k, v in CAPS.items()):
        raise RuntimeError("unexpected simulator protocol")
    return ev, LocalSim


def smoke(sim_cls, libero, ep):
    sim = sim_cls(str(libero))
    try:
        obs = sim.open_episode(**ep)
        views = {k: v.shape for k, v in obs["frames"]}
        if views != {"agentview": (512, 512, 3), "wrist": (512, 512, 3)}:
            raise ValueError(f"unexpected images: {views}")
        print("Simulation only | no inference |", views, obs["instruction"])
    finally:
        sim.close()


def evaluate(ev, sim_cls, libero, out, index):
    ep = case(index)
    folder = out / f"{index:04}"
    folder.mkdir(exist_ok=True)
    scored = folder / "counted.json"
    if scored.exists():
        row = load(scored)
        validate(row)
        if row["index"] != index:
            raise ValueError("saved episode does not match directory")
        print(index, "already counted", row["success"])
        return row
    attempt = folder / str(time.time_ns())
    attempt.mkdir()
    spec = attempt / "episode.json"
    spec.write_text(json.dumps([ep]), encoding="utf-8")
    args = ev.build_arg_parser().parse_args([
        "--libero-repo", str(libero), "--episodes-json", str(spec),
        "--suites", ep["suite"], "--task-ids", str(ep["task_id"]), "--trials-per-task", "1",
        "--mode", "fast", "--served-name", "spar-9b", "--base-url", "http://127.0.0.1:8000/v1",
        "--max-turns", "0", "--no-uuid-image-cache", "--temperature", "0.2",
        "--top-p", "0.95", "--camera-size", "512", "--out", str(attempt / "report.json")])
    if args.backend != "http" or args.compact_window:
        raise ValueError("unexpected inference settings")
    start = time.monotonic()
    with patch.object(ev, "LocalLiberoSim", sim_cls):
        row, = ev.evaluate_libero(args)["episodes"]
    row.update(index=index, seconds=round(time.monotonic() - start, 3))
    (attempt / "raw.json").write_text(json.dumps(row), encoding="utf-8")
    if row["end_reason"].startswith("parse_or_infer_error:"):
        raise RuntimeError(f"review incomplete run: {attempt}; do not silently discard parse errors")
    validate(row)
    # Open exclusively. Every completed failure is counted and retained on resume.
    with scored.open("x", encoding="utf-8") as f:
        json.dump(row, f, ensure_ascii=False, allow_nan=False)
    print(index, row["end_reason"], row["num_turns"], flush=True)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--render", action="store_true", help="check two camera views without vLLM")
    mode.add_argument("--run", action="store_true", help="call local vLLM; uses GPU time")
    parser.add_argument("--libero", type=Path)
    parser.add_argument("--output", type=Path, default=HERE.parent / "runs" / "evaluation")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--count", type=int, default=1)
    args = parser.parse_args()
    if args.start < 1 or args.count < 1 or args.start + args.count - 1 > 2000:
        parser.error("requested range must be within 1..2000")
    ensure_sources()
    ids = range(args.start, args.start + args.count)
    print("Checked evaluator sources | episodes", ids[0], "..", ids[-1], "|", case(ids[0]))
    if not args.run and not args.render:
        return
    if args.libero is None:
        parser.error("--libero is required to simulate")
    out = args.output.resolve()
    if out == DATA or DATA in out.parents:
        parser.error("keep new runs separate from archived data")
    libero = args.libero.resolve()
    configure(libero, out)
    ev, sim = evaluator()
    wins = 0
    for i in ids:
        if args.render:
            smoke(sim, libero, case(i))
        else:
            wins += evaluate(ev, sim, libero, out, i)["success"]
    if args.run:
        print(f"range {ids[0]}..{ids[-1]}: {wins}/{len(ids)}")


if __name__ == "__main__":
    main()
