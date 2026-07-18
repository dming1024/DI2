# DI2 Project Memo

> 下次启动时直接阅读此文件即可了解项目全貌。

## 项目定位

DI-2（Discovery Intelligence 2）是一个**插件化、配置驱动**的药物发现管线框架。

它是 DI-1（Target2Drug，位于 `../DI1/Target2Drug/`）的架构升级版本：
- DI-1：单体工作流，模块硬编码，算法和流程紧耦合
- DI-2：插件化架构，Workflow 只依赖 Plugin Interface，插件可替换
- DI-3（未来）：Planner + Agent + Memory + Knowledge Graph

DI-2 不新增算法，纯粹是工程重构。

## 项目路径

```
/home/dongl/drug_discovery/DI2/       ← 本仓库
/home/dongl/drug_discovery/DI1/       ← DI1 原始项目（依赖它的 models/ 和部分源码）
/home/dongl/drug_discovery/GraphDTA/  ← GraphDTA 训练（screening 插件的算法来源）
```

## 架构

```
                    WorkflowContext (config, logger, cache, artifact_store)
                           │
                    Workflow Engine (8 固定阶段)
                           │
                    Plugin Manager (discover, register, get, validate)
                           │
                    BasePlugin (ABC: init → validate → run → postprocess → cleanup)
                           │
              ┌────────┬──────┼──────┬────────┐
           Artifact  Artifact  Artifact  Artifact  Artifact
```

**核心原则：**
- Workflow 永不直接调用算法实现
- 插件永不互相调用
- 插件选择由 YAML 配置驱动（`configs/plugins.yaml`）
- 所有数据通过不可变的 Artifact 传递

## 8 个 Pipeline Stage

```
assessment → structure → pocket → screening → docking → admet → ranking → report
```

| Stage | Active Plugin | plugin_id | 依赖 |
|-------|--------------|-----------|------|
| assessment | AssessmentPlugin | `sample` | sample_data + scoring_engine |
| structure | StructurePlugin | `pdb` | Bio.PDB, requests → PDB/AlphaFold |
| pocket | PocketPlugin | `fpocket` | fPocket (fallback: default box) |
| screening | ScreeningPlugin | `graphdta` | PyTorch, ESM2, ChemBERTa |
| docking | DockingPlugin | `vina` | AutoDock Vina |
| admet | ADMETPlugin | `simple` | RDKit (QED/Lipinski/PAINS) |
| ranking | RankingPlugin | `weighted` | 加权共识评分 |
| report | ReportPlugin | `html` | JSON + HTML 报告 |

备选 admet 插件：`admet-ai`（深度学习版本，但依赖 torch==2.5.0，与 GPU PyTorch 2.11 冲突）

## 环境

```bash
conda activate geometric
python: /home/dongl/miniconda3/envs/geometric/bin/python
pytorch: 2.11.0+cu128 (RTX 5060 GPU working)
```

## 关键命令

```bash
# 运行完整管线
python scripts/run_pipeline.py --gene EGFR --disease NSCLC

# 指定化合物库
python scripts/run_pipeline.py --gene EGFR --library data/compounds.csv

# 运行所有测试 (96 tests)
python -m pytest tests/ -v

# 运行特定测试
python -m pytest tests/test_e2e.py -v
```

## 已知限制

| 问题 | 状态 | 说明 |
|------|------|------|
| GPU (RTX 5060) | ✅ 已解决 | PyTorch 2.11+cu128 |
| Compound Library | ✅ 已解决 | 100 分子内置 + CSV 文件加载 |
| fPocket | ⚠️ 需 apt | 无 sudo，走 fallback |
| ADMET-AI | ⚠️ 版本冲突 | 需 torch 2.5.0，和 GPU 版冲突 |
| screening GPU | ⚠️ 需 2.11 | torch 2.6+cu124 不支持 sm_120 |

## GitHub

- 仓库：https://github.com/dming1024/DI2
- Remote: `origin https://github.com/dming1024/DI2.git`
- 推送时如需 token：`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`

## 文档位置

```
docs/superpowers/specs/   ← 设计 spec (3 份)
docs/superpowers/plans/   ← 实施 plan (3 份)
.superpowers/sdd/progress.md  ← 进度账本
README.md                 ← 用户文档
CLAUDE.md                 ← 本备忘录
```

## 当前状态（2026-07-18）

- Phase 1 ✅：Core Framework（8 个核心组件, 52 tests）
- Phase 2A ✅：5 个插件（structure, pocket, screening, admet, report）
- Phase 2B ✅：4 个插件（assessment, docking, admet-ai, ranking）
- **全管线 E2E 验证通过**：EGFR, 100 compounds, GPU, 8/8 stages SUCCESS
- 96 tests, 0 failures

## 下一步（Phase 3: Validation）

1. 全管线回归测试，和 DI-1 结果对标
2. fPocket 安装后测试真实 pocket detection
3. 解决 ADMET-AI 的 GPU 兼容（可能需要独立 conda 环境）
4. 性能基准测试
5. Phase 4: DI-2 v1.0 Release

## DI-1 参考信息

DI-1 位于 `/home/dongl/drug_discovery/DI1/Target2Drug/`，关键文件：
- `workflow/engine.py` → DI2 的 WorkflowEngine 灵感来源
- `workflow/contracts.py` → DI2 `core/contracts.py` 的来源
- `scripts/run_pipeline.py` → CLI 模板
- `models/` → DI2 通过 symlink 引用

## 设计决策记录

1. **Plugin 用 ABC 而非 Protocol** — 需要强制元数据（plugin_id, version 等）和默认 cleanup()
2. **数据流用 Artifact 而非 ctx.previous dict** — 每个 Artifact 自带 provenance
3. **配置 3 层体系** — Framework Config / Workflow Config / Plugin Config
4. **日志用 event + payload 结构** — 跨 ELK/Grafana 可直接消费
5. **Cache key 用 compound key** — workflow_id + stage + plugin_id + config_hash + artifact_hash，防止错误命中
6. **架构冻结** — 任何 DI-3 概念（Planner, Agent, Memory, Dynamic Planning）不进入 DI-2
