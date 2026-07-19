# DI2 Project Memo

> 下次启动时直接阅读此文件即可了解项目全貌。最后更新：2026-07-19。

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
- 架构冻结 — DI-3 概念不进入 DI-2

## 8 个 Pipeline Stage

```
assessment → structure → pocket → screening → docking → admet → ranking → report
```

| Stage | Active Plugin | plugin_id | 依赖 | 状态 |
|-------|--------------|-----------|------|------|
| assessment | AssessmentPlugin | `sample` | sample_data + scoring_engine | ✅ |
| structure | StructurePlugin | `pdb` | Bio.PDB, requests → PDB/AlphaFold | ✅ |
| pocket | PocketPlugin | `p2rank` | P2Rank (需 Java 11+) | ✅ |
| screening | ScreeningPlugin | `graphdta` | PyTorch, ESM2, ChemBERTa (GPU: 2.11+cu128) | ✅ |
| docking | DockingPlugin | `vina` | AutoDock Vina (conda) + Meeko+gemmi | ✅ |
| admet | ADMETPlugin | `simple` | RDKit (QED/Lipinski/PAINS) | ✅ |
| ranking | RankingPlugin | `weighted` | 加权共识评分 | ✅ |
| report | ReportPlugin | `html` | 专业 HTML + JSON + CSV artifacts | ✅ |

备选 admet 插件：`admet-ai`（深度学习版本，但依赖 torch==2.5.0，与 GPU PyTorch 2.11 冲突）

## 环境

```bash
conda activate geometric
python: /home/dongl/miniconda3/envs/geometric/bin/python
pytorch: 2.11.0+cu128 (RTX 5060 GPU working, sm_120 supported)
```

**关键依赖：** pyyaml, pytest, torch, torch-geometric, transformers, biopython, requests, rdkit, vina, meeko, gemmi

**注意：**
- PyTorch 必须 2.11+cu128（2.6+cu124 不支持 RTX 5060 sm_120）
- transformers 必须 < 5（4.57.6 已验证）
- numpy 必须 < 2（1.26.4 已验证）
- Vina parser bug 已修复（取 `parts[1]` 第二列而非 `parts[0]`）
- `-B` 参数禁止 .pyc 缓存，避免 Vina parser 使用旧版本

## 关键命令

```bash
conda activate geometric

# 运行完整管线（推荐用 -B 禁止 .pyc 缓存）
python -B scripts/run_pipeline.py --gene EGFR --disease NSCLC

# 指定化合物库
python -B scripts/run_pipeline.py --gene EGFR --library data/compounds.csv

# 运行所有测试 (96 tests)
python -m pytest tests/ -v

# 清除所有 pycache（修改源码后必做）
find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null
find . -name "*.pyc" -delete 2>/dev/null
```

## 输出结构

```
output/<workflow_id>/
├── report/
│   ├── Discovery_Report.html    # 专业 HTML 报告
│   └── report.json              # Machine-readable 完整数据
├── artifacts/
│   ├── assessment.json, structure.json, pocket.json
│   ├── screening.json, screening_result.csv
│   ├── docking.json, docking_result.csv
│   ├── admet.json, admet_result.csv
│   ├── ranking.json, ranking_result.csv
├── config/                      # 配置快照
└── metadata/
    ├── provenance.json, metrics.json, manifest.json
```

## 已知限制 & Bug 修复记录

| 问题 | 状态 | 说明 |
|------|------|------|
| GPU (RTX 5060) | ✅ | PyTorch 2.11+cu128 |
| Compound Library | ✅ | 100 分子内置 + CSV 文件加载 |
| Vina parser bug | ✅ | 旧 parser 取第一列(mode=1)，已修复取第二列(affinity) |
| Vina PATH | ✅ | 用 `shutil.which` + `sys.executable.parent` 找 conda bin |
| Meeko PDBQT | ✅ | 需 meeko + gemmi 两个包 |
| Transformer 兼容 | ✅ | 4.57.6 版本，5.x 有 import 错误 |
| numpy ABI | ✅ | 1.26.4 版本，2.x 不兼容 |
| Pocket (fPocket) | ⚠️ | fPocket 未装，fallback 用蛋白质质心（Bio.PDB 计算） |
| **Pocket (P2Rank)** | ✅ | **已安装，plugins.yaml 已切换为 p2rank** |
| ADMET-AI | ⚠️ 暂缓 | 2.0.1 版本需 torch>=2.8.0 + cuda-toolkit 13.0 + 大量依赖；simple 插件已覆盖 QED/Lipinski/PAINS，暂不迁移 |
| Vina .pyc 缓存 | ⚠️ | 修改源码后必须清除 pycache，否则 ProcessPoolExecutor fork 用旧代码 |

## Docker Score 验证结果（2026-07-19，P2Rank pocket）

使用 `python -B scripts/run_pipeline.py --gene EGFR` 验证：
- 8/8 stages SUCCESS, Workflow: a747c716, 总耗时 ~52s
- P2Rank: 1 pocket, druggability=29.03, center=[16.29, -12.02, -9.73]
- Docking: 100/100 docked, Best: -6.78 (DB00023), Mean: -4.86 kcal/mol
- Top 5: DB00013 (0.676), DB00016 (0.672), DB00003 (0.650), DB00025 (0.642), DB00005 (0.641)
- 对比上次（质心 fallback）: Best ↑7.6% (-6.30→-6.78), Mean ↑3.8% (-4.68→-4.86)

## GitHub

- 仓库：https://github.com/dming1024/DI2
- Remote: `origin https://github.com/dming1024/DI2.git`
- Token: `ghp_xxx`

## 文档位置

```
docs/superpowers/specs/          ← 设计 spec (4 份)
docs/superpowers/plans/          ← 实施 plan (3 份)
.superpowers/sdd/progress.md     ← 进度账本
README.md                        ← 用户文档
CLAUDE.md                        ← 本备忘录
```

## 当前状态（2026-07-19）

- Phase 1 ✅：Core Framework（8 个核心组件, 52 tests）
- Phase 2A ✅：5 个插件（structure, pocket, screening, admet, report）
- Phase 2B ✅：4 个插件（assessment, docking, admet-ai, ranking）
- **Report 系统 ✅**：专业 HTML + JSON + CSV + provenance + manifest
- **Pocket (P2Rank) ✅**：已安装并切换，druggability score 29.03
- **全管线 E2E 回归通过**：EGFR, 100 compounds, GPU, 8/8 SUCCESS, ~52s
- **96 tests, 0 failures**
- **Docking 分数提升**：Best -6.78（↑7.6%）, Mean -4.86（↑3.8%）kcal/mol

## 明天继续（优先事项）

1. ~~🔴 P2Rank 安装~~ ✅ 已完成
2. ADMET-AI GPU 兼容性解决 → **暂缓**（2.0.1 需 torch>=2.8.0 + cuda-toolkit 13.0，依赖过重；simple 插件已满足当前需求）
3. 全管线回归测试，和 DI-1 结果对标
4. Phase 4: DI-2 v1.0 Release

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
5. **Cache key 用 compound key** — 防止错误命中
6. **架构冻结** — 任何 DI-3 概念不进入 DI-2
7. **Pocket fallback 用蛋白质质心** — 无 fPocket 时比 (0,0,0) 好得多
8. **Vina parser 简洁策略** — 等待 `---` 分隔线后取 `parts[1]` 负数
9. **Meeko 替代纯 Python PDBQT** — meeko + gemmi 产出正确格式
