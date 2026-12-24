# 复跑说明

所有命令从仓库根目录执行。演示页和 `python audit.py` 不需要下载权重。以下三种实验分别验证仿真环境、保存的动作和模型的实时决策。

## 1　准备模拟器

使用独立环境。仓库保留了 [Windows 回放环境](windows.freeze.txt)和 [Linux 仿真环境](simulator.freeze.txt)的软件快照。Linux 清单只记录仿真环境的本地依赖，原实验的 PyTorch 来自独立推理环境。具体包能否安装取决于当前系统、Python 版本和可用的软件源。

本地验证用 Windows、Python 3.11.9、NumPy 1.26.4、MuJoCo 3.3.7、robosuite 1.4.0 和 CPU 版 PyTorch。以下为 PowerShell 示例，先安装 CPU 版 PyTorch，再按原环境快照恢复其余依赖。用 `--no-deps` 避免旧版 robosuite 和 bddl 的依赖解析改变已记录组合。只在新环境使用。

```powershell
git clone https://github.com/Lifelong-Robot-Learning/LIBERO.git ../LIBERO
git -C ../LIBERO checkout 8f1084e3132a39270c3a13ebe37270a43ece2a01
py -3.11 -m venv .venv-sim
$py = ".\.venv-sim\Scripts\python.exe"
& $py -m pip install --index-url https://download.pytorch.org/whl/cpu "torch==2.16.0+cpu"
& $py -m pip install --no-deps -r evaluation/windows.freeze.txt
& $py evaluation/run.py --libero ../LIBERO --render
```

在 Linux 上需准备可用的 OpenGL / EGL 环境。使用 Python 3.12 的独立仿真环境，安装兼容的 PyTorch 和清单中的依赖。演示不需要下载 LIBERO 示范数据集，需保留上游仓库的初始状态、任务定义和模型资产。只使用可信来源的代码和初始状态。

## 2　重放独立放碗样例

```bash
python evaluation/replay.py --libero ../LIBERO
```

请使用上一步的模拟器环境，在 Windows 可将 `python` 换成 `& $py`。程序依次执行 [已记录的动作](../data/replay.json)，逐轮比对执行步数、结束状态和成功标记。已在本机验证终局成功，累计 119 步。不同物理引擎版本可能造成轨迹差异，首次不一致时会报出轮号。这个实验不生成新动作，也不计入正式评测。

## 3　可选的 9B 闭环评测

需要自行准备 Linux GPU 推理服务器和本地权重，可能产生 GPU 与存储费用。使用两个独立 Python 环境。这里的客户端只访问本机回环地址。仅在已配置的主机上使用 `--serve` 或 `--run`。

**推理端。** 按[官方项目](https://github.com/manyuan97/spar)准备完整 SPAR 源码和 vLLM 环境，让推理环境可以导入 `spar.rl_engine.rollout.vllm_patches`。原环境用 vLLM 0.34.0、PyTorch 2.14.0 和 Transformers 5.22.2。下载[对应权重版本](https://huggingface.co/manyuan97/SPAR-9B-RL-LIBERO-Fast/tree/687eef37396ac265732b496f26148beadee94365)的全部模型和分词器文件。设置 `MODEL_DIR` 为本地模型目录。启动前会核对权重文件大小和 SHA-256。

```bash
python evaluation/serve.py --model "$MODEL_DIR"
python evaluation/serve.py --model "$MODEL_DIR" --serve
```

**仿真端。** 新开终端，回到项目目录并切换到模拟器环境。先确认模型服务的别名为 `spar-9b`，模型路径与已校验的目录一致，且未被其他同名服务替代。先运行预览和单局测试。完整实验用另一个空目录，防止把预检局混入分数。

```bash
python evaluation/run.py --count 2000
python evaluation/run.py --libero ../LIBERO --run --output runs/pilot
python evaluation/run.py --libero ../LIBERO --run --count 2000 --output runs/full
```

- 可用 `--start 501 --count 25` 指定连续区间。每次只为一个输出目录启动一个进程，且不要更换模型或配置后复用旧目录。
- 每局独立保存。正常完成的局包含失败局，重启时原样复用。接口或解析异常保留尝试信息并中止，需核查后再决定如何报告，不能只挑成功结果。
- `evaluation/upstream/` 是从正式实验包取出的七个上游文件，包含标准评测器与 HTTP 客户端。运行前检查各文件的 LF 规范化摘要。[实验配置](../data/protocol.json)保留来源标识及摘要。推理端仍需完整上游代码。
- 本仓库提供的是面向复跑的精简实现。打包时已在本地验证双视角渲染、物理回放和用保存动作替换推理客户端的单局流程。没有在新环境重新安装所有依赖或重新启动付费 GPU 服务。
