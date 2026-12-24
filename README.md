# SPAR-9B Fast · LIBERO 机器人操作评测复现

**单卡 A800 80GB · 40 个任务 · 2,000 局 · 成功 1,982 局（99.10%）**

[在线双相机回放与逐局查询](https://wangrui-robotics.github.io/spar-libero-reproduction/) · [离线演示下载](https://github.com/Wangrui-Robotics/spar-libero-reproduction/releases/latest) · [实验方法](notes/methods.md) · [复跑指南](evaluation/README.md)

这是一项独立复现实验。我使用 [SPAR-9B-RL-LIBERO-Fast 官方权重](https://huggingface.co/manyuan97/SPAR-9B-RL-LIBERO-Fast)和 [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO) 做闭环评测，关注多轮决策能否完成具体任务，以及怎样验证一次长时间运行的结果。工作涵盖单卡推理部署、仿真环境集成、断点续跑、逐局审计和失败分析。训练模型和标准评测器来自上游团队。

| 初始观测 · 固定相机 | 第 10 轮 · 腕部相机 | 第 14 轮 · 环境判定成功 |
|:---:|:---:|:---:|
| ![桌上两只黑碗与目标盘](docs/frames/00_agentview.png) | ![夹起黑碗后靠近盘子](docs/frames/10_wrist.png) | ![黑碗落在盘子上](docs/frames/14_agentview.png) |

上图来自一局独立的放碗调试实验。固定相机和腕部相机各保存 15 张观测，含初始帧。重放 14 个动作共执行 **119 个仿真控制步**。调试局与 40 局试跑都没有计入正式成绩。

## 一分钟复核

下载仓库后可直接双击 [docs/index.html](docs/index.html)。使用 Python 3.11 或更新版本，在仓库根目录执行以下命令。离线复核只使用标准库。

```bash
python audit.py
python -m unittest discover -s tests -v
python tools/build.py --check
```

`python audit.py --csv trials.csv` 会导出逐局表格，目标文件须不存在。若需重建单文件离线演示，运行 `python tools/build.py --offline demo.html`。以上命令不调用模型，不访问机器人。

## 实验结果

对照 [SPAR 论文表 3，Fast 模式](https://arxiv.org/html/2612.22941v1)。各组均包含 10 个任务，每个任务评测 50 个初始状态。差值按本次减论文计算。

| LIBERO 任务组 | 本次成功数 | 本次成功率 | 论文成功率 | 差值（百分点） |
|---|---:|---:|---:|---:|
| Spatial 空间关系 | 492 / 500 | 98.40% | 100.00% | −1.60 |
| Object 物体识别 | 500 / 500 | 100.00% | 100.00% | 0.00 |
| Goal 目标理解 | 495 / 500 | 99.00% | 99.80% | −0.80 |
| Long 长程操作 | 495 / 500 | 99.00% | 98.40% | +0.60 |
| **合计** | **1,982 / 2,000** | **99.10%** | **99.55%** | **−0.45** |

- **动作可解析，任务仍可能失败。** 41,906 轮决策均能解析，共执行 353,754 个控制步。第 70 局的 21 轮输出全部可解析，但 220 个控制步用尽时仍未完成放碗。
- **18 局失败全部触及各自的步数上限。** 最后一轮标记分布为 `budget` 15、`stopped` 2、`reached` 1。仅靠终止标记不能确定是否发生了抓空、滑落或放偏。
- **延迟需要交代测量口径。** 所有轮次平均 867.07 ms，去掉每局第一轮后合并计算的中位数为 868.12 ms。这里统计 HTTP 客户端的一轮请求，包含客户端处理开销。没有复现论文的专用低延迟推理引擎。

## 如何审查实现

| 想核实什么 | 入口 |
|---|---|
| 权重、硬件、环境与上游文件指纹 | [实验配置](data/protocol.json) |
| 如何保证 40 × 50 局不重不漏 | [审计代码](audit.py) · [逐局及逐轮计时](data/episodes.jsonl) · [预期汇总](data/expected.json) |
| 如何分段评测并保留已计分失败 | [评测入口](evaluation/run.py) · [回归测试](tests/test_audit.py) |
| 如何重新执行一次放碗轨迹 | [模拟器回放](evaluation/replay.py) · [动作与状态记录](data/replay.json) |
| 什么是已验证的迁移工作 | [R1-7a 离线样本](data/adapter.json) · [适配范围](notes/methods.md#simulation) |

本项目复现了官方检查点的推理与标准 LIBERO 仿真评测。未重新训练完整 9B 模型。另有 R1-7a 的 34 个独立单步仿真样本和 20 个异常用例，未在真实机械臂上执行。**99.10% 仅指本次 LIBERO 仿真。**

[论文](https://arxiv.org/abs/2612.22941) · [上游 SPAR](https://github.com/manyuan97/spar) · [数据与第三方许可](attribution/README.md)
