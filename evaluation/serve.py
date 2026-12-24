"""Print the single-GPU command by default. Start only with --serve and verified local weights."""
import argparse
import hashlib
import json
import os
import shlex
from pathlib import Path


def main():
    cfg = json.loads((Path(__file__).resolve().parents[1] / "data/protocol.json").read_text("utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--serve", action="store_true")
    args = parser.parse_args()
    path = args.model.resolve()
    command = ["vllm", "serve", str(path), "--host", "127.0.0.1", "--port", "8000",
               "--served-model-name", "spar-9b", "--tensor-parallel-size", "1",
               "--dtype", "bfloat16", "--gpu-memory-utilization", "0.85",
               "--max-model-len", "260096", "--max-num-seqs", "1",
               "--limit-mm-per-prompt", '{"image":1016}', "--enable-prefix-caching",
               "--mamba-cache-mode", "align", "--worker-extension-cls",
               "spar.rl_engine.rollout.vllm_patches.Fp32ModulesWorkerExtension"]
    print(shlex.join(command), flush=True)
    if not args.serve:
        return
    from importlib.metadata import version
    if version("vllm").split("+")[0] != cfg["hardware"]["vllm"]:
        raise SystemExit("check the vLLM version against data/protocol.json")
    import spar.rl_engine.rollout.vllm_patches as patches
    if not hasattr(patches, "Fp32ModulesWorkerExtension"):
        raise SystemExit("install the full upstream SPAR package in the serving environment")
    ref = cfg["model"]
    weights = path / ref["weight_file"]
    if weights.stat().st_size != ref["weight_bytes"]:
        raise SystemExit("wrong weight size")
    with weights.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != ref["weight_sha256"]:
            raise SystemExit("wrong weight checksum")
    os.environ.update(PEAR_ROLLOUT_FP32_MODULES="A_log", HF_HUB_OFFLINE="1")
    os.execvp(command[0], command)


if __name__ == "__main__":
    main()
