# DI-2 管线使用说明 — 插件替换指南

> 版本：1.0 | 最后更新：2026-07-19

---

## 目录

1. [架构概览](#1-架构概览)
2. [管线 Stages 与 Plugins](#2-管线-stages-与-plugins)
3. [每个 Stage 的当前实现详解](#3-每个-stage-的当前实现详解)
4. [如何替换现有 Plugin](#4-如何替换现有-plugin)
5. [如何创建新的 Plugin](#5-如何创建新的-plugin)
6. [备选 Plugin 清单](#6-备选-plugin-清单)

---

## 1. 架构概览

DI-2 是一个**插件化、配置驱动**的药物发现管线框架。管线分为 8 个固定阶段（Stage），每个 Stage 由具体的插件（Plugin）实现。

```
WorkflowContext → WorkflowEngine (8 固定 Stage) → PluginManager → Plugin (可替换)
```

### 核心概念

| 概念 | 说明 |
|------|------|
| **Stage** | 管线中不可变的处理步骤（共 8 个），顺序固定 |
| **Plugin** | Stage 的具体实现，通过 YAML 配置驱动选择 |
| **PluginManager** | 自动发现、注册、验证所有可用 Plugin |
| **Artifact** | 不可变的数据对象，携带 provenance 元数据，在 Stage 间传递 |

### 核心原则

- Workflow Engine 永远不直接调用算法实现，只依赖 Plugin Interface
- Plugin 之间永不互相调用
- Plugin 选择完全由 `configs/plugins.yaml` 配置驱动
- 所有数据通过不可变的 Artifact 传递

### Plugin 生命周期

```
initialize(config) → validate(input) → run(input) → postprocess(result) → cleanup()
```

---

## 2. 管线 Stages 与 Plugins

管线包含 8 个 Stage，其中前 7 个是分析 Stage，第 8 个是报告生成 Stage：

| # | Stage | 当前 Plugin | plugin_id | 输出 Artifact | 说明 |
|---|-------|------------|-----------|---------------|------|
| 1 | **Target Assessment** | Sample Data Target Assessment | `sample` | `AssessmentResult` | 靶点可药性评估 |
| 2 | **Structure Preparation** | PDB/AlphaFold Structure Resolver | `pdb` | `ProteinStructure` | 蛋白质结构获取 |
| 3 | **Pocket Detection** | P2Rank Binding Site Detector | `p2rank` | `PocketResult` | 结合口袋检测 |
| 4 | **AI Screening** | GraphDTA Zero-Shot Screening | `graphdta` | `ScreeningResult` | 虚拟筛选 |
| 5 | **Docking** | AutoDock Vina Molecular Docking | `vina` | `DockingResult` | 分子对接 |
| 6 | **ADMET** | Simple Rule-Based ADMET Filter | `simple` | `ADMETResult` | 药代/毒性评估 |
| 7 | **Ranking** | Weighted Consensus Ranking | `weighted` | `RankingResult` | 综合排序 |
| 8 | **Report** | Discovery Intelligence Report Generator | `html` | `ReportResult` | 报告生成 |

### 数据流

```
assessment → structure → pocket → screening → docking → admet → ranking → report
     │            │         │          │         │        │         │
     ▼            ▼         ▼          ▼         ▼        ▼         ▼
Assessment  ProteinStr  PocketRes  Screening  Docking  ADMET    Ranking
 Result      ucture      ult        Result     Result   Result   Result
```

---

## 3. 每个 Stage 的当前实现详解

### 3.1 Target Assessment（靶点评估）

| 属性 | 值 |
|------|-----|
| **Plugin ID** | `sample` |
| **方法** | **多维度规则化评分引擎** |
| **版本** | v1.0.0 |
| **依赖** | 无（纯 Python） |

**实现原理：**

样本数据靶点评估器。基于预编译的靶点证据数据，在 8 个维度上评分：

| 维度 | 满分 | 评分依据 |
|------|:----:|---------|
| Disease Relevance（疾病相关性） | 15 | 过表达水平、预后关联、突变频率、文献量 |
| Expression（表达谱） | 15 | 肿瘤表达水平、瘤/正常差异、蛋白证据、组织特异性 |
| Dependency（依赖性） | 15 | CRISPR 依赖性强度、泛癌选择性、突变条件依赖 |
| Mechanism（机制） | 15 | 相关通路数、机制强度、连接疾病标志 |
| Druggability（可药性） | 15 | 已批准药物、临床候选物、活性化合物、模态适配 |
| Safety（安全性） | 10 | 从满分扣分：正常组织风险、常见必需基因、关键器官表达 |
| Clinical Competition（临床竞争） | 10 | 已批准药物数、活跃临床试验、差异化机会 |
| Scenario Fit（场景适配） | 5 | 靶点与所选场景的匹配度 |

**评分流程：**
1. 维度评分 → 2. 原型分类（expression/dependency/mutation/drug/balanced）→ 3. 权重调整 → 4. 加权汇总(0-100) → 5. 等级映射(A-E) → 6. 中文推荐

**数据来源：** 内置 6 个靶点的硬编码证据数据：EGFR、ERBB2、CLDN18、MUC1、BRCA1、KRAS。未匹配到的基因 fallback 到 EGFR。

---

### 3.2 Structure Preparation（结构获取）

| 属性 | 值 |
|------|-----|
| **Plugin ID** | `pdb` |
| **方法** | **PDB 实验结构 + AlphaFold2 预测 fallback** |
| **版本** | v1.0.0 |
| **依赖** | `requests`、`Bio.PDB`（Biopython） |

**实现原理：**

1. 基因符号 → UniProt ID 解析（UniProt REST API）
2. 搜索 wwPDB 数据库查找实验结构（RCSB Search API）
3. 若找到且 `prefer_experimental=true`，下载 PDB 文件
4. 若未找到或 `prefer_experimental=false`，从 AlphaFold DB 下载预测结构
5. 清理 PDB（移除水分子、非标准残基、备选构象）

---

### 3.3 Pocket Detection（口袋检测）

| 属性 | 值 |
|------|-----|
| **Plugin ID** | `p2rank` |
| **方法** | **P2Rank 机器学习结合位点预测器** |
| **版本** | v1.0.0 |
| **依赖** | `prank` 二进制（P2Rank, Java 17）、`numpy`、`Bio.PDB` |

**实现原理：**

P2Rank 是一个基于随机森林（Random Forest）的结合位点预测工具。它在蛋白质表面采样溶剂可及表面点（SAS points），提取几何、物理化学、进化保守性等特征，然后用随机森林模型对每个表面斑块评分。

1. 在蛋白质表面生成 SAS 点
2. 计算每个点的特征向量（化学、体积、凸起、B因子、原子类型表）
3. 随机森林预测每个点为配体可及的概率
4. 聚类高概率点为口袋区域
5. 输出口袋排名、中心坐标、分数、概率

Fallback：若 P2Rank 失败，使用 Bio.PDB 计算蛋白质几何质心作为默认口袋。

---

### 3.4 AI Screening（虚拟筛选）

| 属性 | 值 |
|------|-----|
| **Plugin ID** | `graphdta` |
| **方法** | **GraphDTA 零样本跨模态相似度筛选** |
| **版本** | v1.0.0 |
| **依赖** | `torch`、`transformers`、`numpy` |

**实现原理：**

零样本（Zero-Shot）虚拟筛选，不需要针对特定靶点训练模型。

1. **蛋白质编码**：使用 **ESM2**（`esm2_t30_150M_UR50D`）Transformer 模型将蛋白质序列编码为 640 维向量
2. **化合物编码**：使用 **ChemBERTa**（`ChemBERTa-77M-MLM`）Transformer 模型将每个化合物的 SMILES 编码为 600 维向量
3. **投影**：通过固定的随机投影矩阵将两个向量投影到共享的 256 维空间
4. **排序**：计算蛋白质向量与所有化合物向量的余弦相似度，按降序排列

---

### 3.5 Docking（分子对接）

| 属性 | 值 |
|------|-----|
| **Plugin ID** | `vina` |
| **方法** | **AutoDock Vina 迭代局部搜索 / 基于知识的评分函数** |
| **版本** | v1.0.0 |
| **依赖** | `vina` 二进制（AutoDock Vina）、`rdkit`、`openbabel`（可选） |

**实现原理：**

1. **受体准备**：PDB → PDBQT 格式（OpenBabel 或纯 Python fallback）
2. **配体准备**：SMILES → 3D 构象 → PDBQT（RDKit + Meeko）
3. **搜索盒子**：以 P2Rank 检测到的口袋中心为搜索盒中心，加 padding
4. **对接执行**：每个配体独立调用 `vina` 子进程（AutoDock Vina 使用随机全局优化 + 基于知识的评分函数：空间位阻、疏水、氢键、扭转项）
5. **并行化**：通过 `ProcessPoolExecutor` 多 CPU 并行对接

---

### 3.6 ADMET（药代/毒性评估）

| 属性 | 值 |
|------|-----|
| **Plugin ID** | `simple` |
| **方法** | **基于规则的 ADMET 过滤（QED + SA Score + Lipinski + PAINS）** |
| **版本** | v1.0.0 |
| **依赖** | `rdkit` |

**实现原理：**

对每个化合物进行 4 项过滤：

| 过滤器 | 说明 | 范围 |
|--------|------|------|
| **QED** | 药物相似性量化评估（加权组合 MW、LogP、HBD、HBA、极性表面积、可旋转键、警报结构） | 0–1 |
| **SA Score** | 合成可及性（基于分子量、可旋转键、环数等经验启发式） | 1–10 |
| **Lipinski (Ro5)** | 类药五规则：MW≤500、LogP≤5、HBD≤5、HBA≤10，违反 ≤1 条为通过 | Pass/Fail |
| **PAINS** | 泛分析干扰化合物：子结构匹配 SMARTS 模式库 | Flag: True/False |

---

### 3.7 Ranking（综合排序）

| 属性 | 值 |
|------|-----|
| **Plugin ID** | `weighted` |
| **方法** | **加权共识评分** |
| **版本** | v1.0.0 |
| **依赖** | `numpy`、`rdkit` |

**实现原理：**

将前面 3 个 Stage 的结果（Screening、Docking、ADMET）整合为单一分数，按公式：

```
final_score = 0.30 × ai_norm + 0.30 × dock_norm + 0.15 × QED
            + 0.10 × novelty − 0.10 × SA_penalty − 0.05 × pains_penalty
```

其中：
- `ai_norm`：GraphDTA 余弦相似度的 min-max 归一化值
- `dock_norm`：Vina 结合能的 min-max 归一化并反转（越负越好）
- `QED`：RDKit 药物相似性分值
- `novelty`：1 - 与已知药物集的最大 Tanimoto 相似度（无参考集时默认为 1.0）
- `SA_penalty`：SA Score / 10
- `pains_penalty`：PAINS 匹配则为 1.0

---

### 3.8 Report（报告生成）

| 属性 | 值 |
|------|-----|
| **Plugin ID** | `html` |
| **方法** | **HTML 专业报告 + JSON/CSV 机器可读输出** |
| **版本** | v2.0.0 |
| **依赖** | 无外部依赖 |

输出 `output/<workflow_id>/report/Discovery_Report.html` 及完整的 JSON/CSV/provenance 文件。

---

## 4. 如何替换现有 Plugin

### 4.1 基本步骤

替换任何 Stage 的 Plugin 只需两步：

1. **确认新 Plugin 已存在**（在 `plugins/<stage>/` 目录下）
2. **修改 `configs/plugins.yaml`** 中对应 Stage 的 `plugin_id`

### 4.2 示例：切换 Pocket 检测方法

```yaml
# configs/plugins.yaml
stages:
  pocket:
    # 使用 P2Rank（当前）
    plugin_id: p2rank
    config:
      top_pockets: 3
      threads: 4

    # 切换回 fPocket（如果已安装）
    # plugin_id: fpocket
    # config:
    #   top_pockets: 3
```

只需取消注释 `fpocket` 的配置并注释 `p2rank`，然后重新运行：

```bash
python -B scripts/run_pipeline.py --gene EGFR --disease NSCLC
```

### 4.3 示例：切换 ADMET 方法

```yaml
stages:
  admet:
    # 当前：基于规则的简单 ADMET（rdkit）
    plugin_id: simple
    config:
      models: [qed, sa_score, lipinski, pains]

    # 备选：深度学习 ADMET-AI（需 torch 2.5.0，注意与当前 GPU torch 2.11 可能冲突）
    # plugin_id: admet-ai
    # config:
    #   model_dir: ./models/admet_ai
```

### 4.4 示例：切换 Screening 方法

当前只有一个 screening plugin（`graphdta`）。若要添加新的 AI 筛选模型（如 DrugBAN），需要：

1. 创建 `plugins/screening/drugban/__init__.py` 实现 `BasePlugin`
2. 在 `configs/plugins.yaml` 中切换：

```yaml
stages:
  screening:
    plugin_id: drugban       # 从 graphdta 切换为 drugban
    config:
      batch_size: 256
      top_n: 500
```

### 4.5 确认替换生效

运行管线后，检查 provenance 输出：

```bash
# 查看每个 stage 实际使用了哪个插件
cat output/<workflow_id>/metadata/provenance.json | python -m json.tool

# 或在 HTML 报告的 "Provenance & Traceability" 表格中查看
```

---

## 5. 如何创建新的 Plugin

### 5.1 目录结构

```
plugins/<stage>/<plugin_id>/
├── __init__.py          # Plugin 类（必须）
├── runner.py            # 外部工具/算法包装（推荐）
├── config.py            # 配置常量（可选）
└── ...
```

### 5.2 模板代码

```python
"""MyNewPlugin — 简要描述"""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import YourResultType

logger = logging.getLogger(__name__)


class MyNewPlugin(BasePlugin):
    # ── 元数据（必须） ──
    plugin_id = "my-plugin"
    plugin_name = "My New Plugin"
    plugin_version = "1.0.0"
    plugin_type = "screening"     # 必须匹配 stage 名称
    supported_inputs = ["ProteinStructure"]
    supported_outputs = ["ScreeningResult"]

    # ── 初始化 ──
    def initialize(self, config: dict) -> None:
        """接收 configs/plugins.yaml 中的 config 字典"""
        self._param = config.get("key", "default")

    # ── 验证 ──
    def validate(self, input: PluginInput) -> bool:
        """检查上游 Artifact 是否满足需求。返回 False 则跳过此 Stage。"""
        if "structure" not in input.target:
            return False
        return "ProteinStructure" in input.target["structure"].outputs

    # ── 核心逻辑 ──
    def run(self, input: PluginInput) -> PluginResult:
        # 1. 读取上游 Artifact
        struct = input.target["structure"].outputs["ProteinStructure"].data
        pdb_path = struct.pdb_path

        # 2. 执行你的算法
        result_data = YourResultType(...)

        # 3. 构建 ArtifactMeta（provenance）
        meta = ArtifactMeta(
            artifact_id=f"screening-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="your-checksum",
        )

        # 4. 返回 PluginResult
        return PluginResult(
            status="SUCCESS",
            outputs={
                "ScreeningResult": Artifact("ScreeningResult", meta=meta, data=result_data)
            },
            metrics={"num_compounds": 100},
            logs=["Screening completed"],
        )

    # ── 后处理和清理 ──
    def postprocess(self, result: PluginResult) -> PluginResult:
        return result

    def cleanup(self) -> None:
        pass
```

### 5.3 关键规则

| 规则 | 说明 |
|------|------|
| **文件位置** | 必须放在 `plugins/<stage>/<plugin_id>/__init__.py` |
| **类名** | 任意，但必须是 `BasePlugin` 的子类 |
| **plugin_type** | 必须精确匹配 stage 名称（如 `"screening"`） |
| **plugin_id** | 必须唯一，用于 `plugins.yaml` 引用 |
| **supported_inputs** | 声明依赖的上游 Artifact 类型 |
| **supported_outputs** | 声明产出的 Artifact 类型 |
| **PluginManager 自动发现** | 无需手动注册，启动时自动扫描发现 |
| **不可调用其他 Plugin** | 只能通过 `input.target` 读取上游结果，不可直接 import 其他 Plugin |

### 5.4 配置新 Plugin

创建 Plugin 后，在 `configs/plugins.yaml` 中配置：

```yaml
stages:
  screening:
    plugin_id: my-plugin          # ← 使用你的 plugin_id
    config:
      key: value                  # ← 传给 initialize() 的配置
```

---

## 6. 备选 Plugin 清单

### 已实现的备选 Plugin

| Stage | Plugin ID | 名称 | 状态 | 说明 |
|-------|-----------|------|------|------|
| assessment | `sample` | Sample Data Target Assessment | ✅ 当前使用 | 硬编码样本数据 |
| assessment | `null` | Null Assessment | ✅ 可用 | 返回空评估，用于测试 |
| structure | `pdb` | PDB/AlphaFold Structure Resolver | ✅ 当前使用 | PDB + AlphaFold fallback |
| structure | `null` | Null Structure | ✅ 可用 | 返回空结构，用于测试 |
| pocket | `p2rank` | P2Rank Binding Site Detector | ✅ 当前使用 | 随机森林 ML 口袋检测 |
| pocket | `fpocket` | fPocket Binding Site Detector | ⚠️ 需要 fPocket 二进制 | 几何口袋检测 |
| pocket | `null` | Null Pocket | ✅ 可用 | 返回空口袋，用于测试 |
| screening | `graphdta` | GraphDTA Zero-Shot Screening | ✅ 当前使用 | ESM2 + ChemBERTa |
| screening | `null` | Null Screening | ✅ 可用 | 返回空筛选，用于测试 |
| docking | `vina` | AutoDock Vina | ✅ 当前使用 | 基于知识的评分函数 |
| docking | `null` | Null Docking | ✅ 可用 | 返回空对接，用于测试 |
| admet | `simple` | Simple Rule-Based ADMET | ✅ 当前使用 | QED/Lipinski/PAINS |
| admet | `admet-ai` | ADMET-AI Deep Learning | ⚠️ 需 torch 2.5.0 | 深度学习预测（与当前 GPU torch 2.11 冲突） |
| admet | `null` | Null ADMET | ✅ 可用 | 返回空评估，用于测试 |
| ranking | `weighted` | Weighted Consensus Ranking | ✅ 当前使用 | 加权共识 |
| ranking | `null` | Null Ranking | ✅ 可用 | 返回空排序，用于测试 |
| report | `html` | HTML Report Generator | ✅ 当前使用 | 专业 HTML 报告 |
| report | `null` | Null Report | ✅ 可用 | 不生成报告，用于测试 |

### 计划中的 Plugin

| Stage | 候选 Plugin | 方法 | 优先级 |
|-------|------------|------|--------|
| assessment | `opentargets` | 实时 Open Targets API 数据 | 中 |
| assessment | `literature` | NLP 文献挖掘 | 低 |
| structure | `esmfold` | ESMFold 本地预测 | 中 |
| pocket | `deepsite` | 深度学习口袋检测 | 中 |
| screening | `drugban` | DrugBAN 双线性注意力网络 | 中 |
| screening | `diffdock` | 扩散模型对接 | 低 |
| docking | `smina` | Smina 对接（Vina 定制版） | 低 |
| docking | `gnina` | 深度学习增强对接 | 低 |
| admet | `swissadme` | SwissADME 风格预测 | 中 |

---

## 附录 A：配置文件位置

```
configs/
├── global.yaml        # 框架配置（路径、运行时）
├── workflow.yaml      # 工作流配置（Stage 列表、失败策略、重试）
├── plugins.yaml       # ★ Plugin 选择与配置（切换 Plugin 只需修改此文件）
├── logging.yaml       # 日志配置（级别、输出、格式）
└── cache.yaml         # 缓存配置（TTL、后端、限制）
```

## 附录 B：常用命令

```bash
# 激活环境
conda activate geometric

# 运行完整管线（推荐用 -B 禁止 .pyc 缓存）
python -B scripts/run_pipeline.py --gene EGFR --disease NSCLC

# 指定化合物库
python -B scripts/run_pipeline.py --gene EGFR --library data/compounds.csv

# 运行所有测试
python -m pytest tests/ -v

# 清除所有 pycache（修改源码后必做）
find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null

# 查看可用 Plugin
python -c "from core.plugin_manager import PluginManager; pm = PluginManager(); pm.discover(); pm.report()"

# 查看 provenance（确认每个 Stage 用了哪个 Plugin）
cat output/<workflow_id>/metadata/provenance.json | python -m json.tool
```
