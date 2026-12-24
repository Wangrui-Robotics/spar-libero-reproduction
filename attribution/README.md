# 来源与许可

本仓库是独立复现项目，与上游团队没有隶属关系。

- 论文 [Scaling Native Robot Control in Foundation Models from Pre-Training to Real-Time Deployment](https://arxiv.org/abs/2612.22941)。对照数字采用表 3 的 Fast 模式。
- [SPAR](https://github.com/manyuan97/spar) 的权利归其贡献者。 `evaluation/upstream/` 仅含原实验包所需的七个 Python 文件，保留上游内容并规范化文件换行。参见 [Apache-2.0 许可](SPAR-LICENSE.txt) 及 [NOTICE](SPAR-NOTICE.txt)。模型权重归其原权利人，见[模型卡](https://huggingface.co/manyuan97/SPAR-9B-RL-LIBERO-Fast)。本项目不分发模型权重。
- [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO) 由 Lifelong Robot Learning 团队发布。参见[代码许可](LIBERO-LICENSE.txt)及[数据许可 CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。任务名称来自 LIBERO，另附中文描述。回放图为本次独立调试时由 LIBERO、[robosuite](https://github.com/ARISE-Initiative/robosuite) 和 [MuJoCo](https://github.com/google-deepmind/mujoco) 渲染的观测。未收录上游训练数据或模型资产库。
- `data/episodes.jsonl` 是本项目正式实验记录的字段子集。演示局单独保存。 `data/adapter.json` 是本项目独立的离线适配诊断结果。机器人参考资料见[宇树 R1-7A](https://github.com/unitreerobotics/R1-7A)。
- 项目新增脚本、网页和实验记录未另行指定开放许可。第三方材料各自遵循原许可。
