# 🧪 DI-2 插件开发指南 — Step by Step

> 本指南将带你从零开始，为 DI-2 药物发现管线的任意 Stage 添加一个新插件。即使你从未接触过 DI-2 的代码，跟着步骤走也能顺利完成。

---

## 📑 目录

1. [先理解：什么是插件？](#1-先理解什么是插件)
2. [插件解剖：BasePlugin 的结构](#2-插件解剖baseplugin-的结构)
3. [实战：创建一个新 Screening 插件](#3-实战创建一个新-screening-插件)
4. [插件生命周期详解](#4-插件生命周期详解)
5. [Artifact 契约（输入输出类型）](#5-artifact-契约输入输出类型)
6. [配置你的插件](#6-配置你的插件)
7. [测试你的插件](#7-测试你的插件)
8. [完整开发 Checklist](#8-完整开发-checklist)
9. [常见问题排查](#9-常见问题排查)

---

## 1. 先理解：什么是插件？

在 DI-2 中，**插件（Plugin）** 就是一个可以替换的"算法模块"。整个药物发现管线有 8 个阶段（Stage）：

```
assessment → structure → pocket → screening → docking → admet → ranking → report
```

每个 Stage 可以有不同的插件来实现。比如 `screening` 阶段，你可以用：

- `zero_shot` 模式 — 用 ESM2 + ChemBERTa 做余弦相似度排序
- `graphdta` 模式 — 用 GINConvNet 双塔模型做亲和力预测
- 未来你自己写的任意算法

### 核心规则

- 插件之间**不能互相调用** — 它们是完全独立的
- 数据通过**不可变的 Artifact** 传递
- 插件的选择由 **YAML 配置文件** 决定，不需要改代码

> 💡 **类比：** 把每个 Stage 想象成一个"插座"，每个 Plugin 是一个可以插上去的"电器"。换电器不需要重新布线（改 Workflow 代码），只需要拔下来换一个插上去（改 YAML 配置）。

---

## 2. 插件解剖：BasePlugin 的结构

每个插件都是一个 Python 类，继承自 `BasePlugin`。它**必须**实现以下内容：

| 元素 | 说明 | 示例 |
|------|------|------|
| `plugin_id` | 唯一标识符，小写+连字符 | `"my-screening"` |
| `plugin_name` | 人类可读的名称 | `"My Screening Plugin"` |
| `plugin_version` | 语义化版本号 | `"1.0.0"` |
| `plugin_type` | 属于哪个 Stage | `"screening"` |
| `supported_inputs` | 需要上游提供什么 Artifact | `["ProteinStructure"]` |
| `supported_outputs` | 会产出什么 Artifact | `["ScreeningResult"]` |
| `initialize()` | 初始化（读配置、加载模型） | — |
| `validate()` | 检查输入是否满足条件 | — |
| `run()` | 执行核心计算 | — |
| `postprocess()` | 结果后处理（可选） | — |
| `cleanup()` | 清理资源（可选） | — |

---

## 3. 实战：创建一个新 Screening 插件

假设我们要创建一个名为 `random-screening` 的插件，它用随机分数对化合物排序（仅用作教学示例）。我们将一步一步完成。

### Step 1：确定你要扩展的 Stage

8 个 Stage 的 `plugin_type` 分别是：

| Stage | plugin_type | 需要的输入 Artifact | 需要产出的输出 Artifact |
|-------|-------------|--------------------|------------------------|
| assessment | `assessment` | （无，从 gene symbol 开始） | `AssessmentResult` |
| structure | `structure` | `AssessmentResult` | `ProteinStructure` |
| pocket | `pocket` | `ProteinStructure` | `PocketResult` |
| screening | `screening` | `ProteinStructure` | `ScreeningResult` |
| docking | `docking` | `ProteinStructure` + `PocketResult` + `ScreeningResult` | `DockingResult` |
| admet | `admet` | `ScreeningResult` | `ADMETResult` |
| ranking | `ranking` | `ScreeningResult` + `DockingResult` + `ADMETResult` | `RankingResult` |
| report | `report` | 所有上游 Artifact | `ReportResult` |

我们要扩展 **screening**，所以：`plugin_type = "screening"`，输入需要 `ProteinStructure`，输出要 `ScreeningResult`。

### Step 2：创建插件目录

插件目录的规范路径是：

```
plugins/<stage>/<plugin_id>/__init__.py
```

在终端执行：

```bash
mkdir -p plugins/screening/random-screening
```

> 📁 **目录结构确认：** 现在你的目录应该是 `plugins/screening/random-screening/`，里面暂时是空的。

### Step 3：编写插件代码

创建文件 `plugins/screening/random-screening/__init__.py`：

```python
"""RandomScreeningPlugin — 随机打分排序（教学示例）"""
from __future__ import annotations

from datetime import datetime
import logging
import random

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ScreeningResult, ScoredCompound

logger = logging.getLogger(__name__)


class RandomScreeningPlugin(BasePlugin):
    # ── 元数据（必须） ──────────────────────────────
    plugin_id = "random-screening"
    plugin_name = "Random Scoring Screening"
    plugin_version = "1.0.0"
    plugin_type = "screening"
    supported_inputs = ["ProteinStructure"]
    supported_outputs = ["ScreeningResult"]

    # ── 初始化 ──────────────────────────────────────
    def initialize(self, config: dict) -> None:
        """读取配置参数。config 来自 plugins.yaml 中该插件的 config 块。"""
        self._seed = config.get("seed", 42)
        self._top_n = config.get("top_n", 100)

    # ── 验证 ────────────────────────────────────────
    def validate(self, input: PluginInput) -> bool:
        """检查上游是否提供了必要的 Artifact。"""
        if "structure" not in input.target:
            return False
        return "ProteinStructure" in input.target["structure"].outputs

    # ── 核心计算 ────────────────────────────────────
    def run(self, input: PluginInput) -> PluginResult:
        """从 ScreeningResult 中获取化合物列表，随机打分排序。"""
        try:
            # 1. 获取上游数据
            screening_artifact = (
                input.target["screening"].outputs["ScreeningResult"]
            )
            screening_data = screening_artifact.data
            compounds = screening_data.ranked_compounds

            # 2. 核心算法：随机打分
            random.seed(self._seed)
            scored = []
            for c in compounds:
                scored.append(ScoredCompound(
                    compound_id=c.compound_id,
                    smiles=c.smiles,
                    ai_score=random.random(),  # 0~1 随机分数
                ))

            # 3. 排序
            scored.sort(key=lambda x: x.ai_score, reverse=True)
            scored = scored[:self._top_n]

            # 4. 包装成 ScreeningResult
            result = ScreeningResult(
                ranked_compounds=scored,
                protein_embedding=None,
                elapsed_seconds=0.0,
            )

            # 5. 创建 Artifact 元数据（必须包含 provenance）
            meta = ArtifactMeta(
                artifact_id=f"random-screen-{input.workflow_id}",
                produced_by=self.plugin_id,
                plugin_version=self.plugin_version,
                created_at=datetime.now(),
                checksum="random-" + str(len(scored)),
            )

            # 6. 返回成功结果
            return PluginResult(
                status="SUCCESS",
                outputs={
                    "ScreeningResult": Artifact(
                        "ScreeningResult", meta=meta, data=result
                    )
                },
                metrics={"num_compounds": len(scored)},
                logs=[f"Random scored {len(scored)} compounds"],
            )

        except Exception as e:
            logger.exception("Random screening failed")
            return PluginResult(
                status="FAILED",
                errors=[str(e)],
                logs=[f"Failed: {e}"],
            )

    # ── 后处理（可选） ──────────────────────────────
    def postprocess(self, result: PluginResult) -> PluginResult:
        """对结果做后处理。不需要修改则原样返回。"""
        return result

    # ── 清理（可选） ────────────────────────────────
    def cleanup(self) -> None:
        """释放资源，如 GPU 显存、临时文件等。"""
        pass
```

### Step 4：插件自动发现

**不需要手动注册！** DI-2 的 `PluginManager` 会在启动时自动扫描 `plugins/` 目录，找到所有 `BasePlugin` 的子类。

验证插件被发现：

```bash
conda activate geometric
python -B -c "
from core.plugin_manager import PluginManager
pm = PluginManager()
pm.discover('plugins')
pm.register_all()
# 查看 screening 类型的所有插件
plugs = pm.list_by_type('screening')
for p in plugs:
    print(f'  {p.plugin_id} — {p.plugin_name} v{p.plugin_version}')
"
```

你应该能在输出中看到新的 `random-screening`。

### Step 5：在配置中启用你的插件

编辑 `configs/plugins.yaml`，将 screening 的 `plugin_id` 改为你的新插件：

```yaml
screening:
  plugin_id: random-screening      # ← 改为你的 plugin_id
  config:
    seed: 123                      # ← 你的自定义参数
    top_n: 50                      # ← 你的自定义参数
```

> ⚠️ **注意：** YAML 缩进必须用空格（不能用 Tab）。`config` 下的参数会自动传给 `initialize(config)`。

### Step 6：运行验证

```bash
conda activate geometric
python -B scripts/run_pipeline.py --gene EGFR
```

如果一切正常，你会看到：

```
[SUCCESS] screening → ['ScreeningResult']
```

🎉 恭喜！你的第一个 DI-2 插件已经跑通了！

---

## 4. 插件生命周期详解

WorkflowEngine 调用每个插件的顺序是固定的：

```
  PluginManager.get(plugin_id)
       │
       ▼
  plugin.initialize(config)    ← 读取配置、加载模型
       │
       ▼
  plugin.validate(input)       ← 检查输入是否满足条件
       │
       ├─ False → 跳过（STAGE_SKIPPED）
       │
       └─ True
            │
            ▼
       plugin.run(input)       ← 核心计算
            │
            ▼
       plugin.postprocess(result) ← 后处理（可选）
            │
            ▼
       plugin.cleanup()        ← 释放资源（可选）
```

> 💡 **关键点：**
> - `initialize` 只调用**一次**，适合加载模型权重等重操作
> - `run` 是核心，每次管线执行时调用
> - `validate` 返回 `False` 不会导致管线失败，只是跳过该阶段
> - `cleanup` 在 `run` 之后**总是**会执行（即使 run 失败）

---

## 5. Artifact 契约（输入输出类型）

所有插件间的数据都通过 `core/contracts.py` 中定义的**冻结数据类**传递。创建插件前，你必须确认：

1. **你的插件需要什么输入？** → 设对 `supported_inputs`
2. **你的插件产出什么输出？** → 设对 `supported_outputs`

### 如何获取上游数据

```python
def run(self, input: PluginInput) -> PluginResult:
    # 获取结构数据
    struct = input.target["structure"].outputs["ProteinStructure"].data
    protein_sequence = struct.protein_sequence  # str
    pdb_path = struct.pdb_path                  # Path | None

    # 获取筛选结果
    screen = input.target["screening"].outputs["ScreeningResult"].data
    compounds = screen.ranked_compounds  # List[ScoredCompound]

    # 遍历化合物
    for c in compounds:
        print(c.compound_id, c.smiles, c.ai_score)
```

### 现有 Contract 类型速查

| Contract 类型 | 关键字段 |
|--------------|---------|
| `AssessmentResult` | `gene_symbol`, `disease`, `total_score`, `scoring_details` |
| `ProteinStructure` | `pdb_path`, `protein_sequence`, `source`, `resolution` |
| `PocketResult` | `pockets: List[Pocket]`（每个有 `center`, `size`, `score`） |
| `ScreeningResult` | `ranked_compounds: List[ScoredCompound]`, `elapsed_seconds` |
| `ScoredCompound` | `compound_id`, `smiles`, `ai_score` |
| `DockingResult` | `poses: List[DockedPose]`（每个有 `binding_energy`, `pose_file`） |
| `ADMETResult` | `profiles: List[ADMETCompoundProfile]`, `risk_flags` |
| `RankingResult` | `hits: List[RankedHit]`（每个有 `final_score`） |
| `ReportResult` | `report_json`, `report_html` |

> 🔍 **查看完整定义：** 打开 `core/contracts.py`，所有 dataclass 都有详细的字段和类型注解。

---

## 6. 配置你的插件

在 `configs/plugins.yaml` 中为你的插件添加配置：

```yaml
screening:
  plugin_id: random-screening
  config:
    # ↓ 这些参数会传给 initialize(config)
    seed: 42          # 随机种子
    top_n: 100        # 返回前 N 个化合物
    my_param: hello   # 你自定义的任意参数
```

在插件中读取：

```python
def initialize(self, config: dict) -> None:
    self._seed = config.get("seed", 42)        # 第二个参数是默认值
    self._top_n = config.get("top_n", 100)
    self._my_param = config.get("my_param", "default")
```

---

## 7. 测试你的插件

创建测试文件 `tests/test_random_screening_plugin.py`：

```python
"""Test RandomScreeningPlugin."""
import pytest
from plugins.screening.random_screening import RandomScreeningPlugin


class TestRandomScreeningPlugin:

    def test_metadata(self):
        """验证插件元数据完整。"""
        p = RandomScreeningPlugin()
        assert p.plugin_id == "random-screening"
        assert p.plugin_type == "screening"
        assert len(p.supported_inputs) > 0
        assert len(p.supported_outputs) > 0

    def test_initialize(self):
        """验证初始化可以正常执行。"""
        p = RandomScreeningPlugin()
        p.initialize({"seed": 123, "top_n": 10})
        assert p._seed == 123
        assert p._top_n == 10

    def test_initialize_with_defaults(self):
        """验证配置缺失时使用默认值。"""
        p = RandomScreeningPlugin()
        p.initialize({})
        assert p._seed == 42      # 默认值
        assert p._top_n == 100    # 默认值

    def test_validate_empty_input(self):
        """验证空输入时 validate 返回 False。"""
        from core.models import PluginInput
        p = RandomScreeningPlugin()
        p.initialize({})
        empty = PluginInput(
            workflow_id="test",
            run_id="test",
            gene="EGFR",
            target={},
            parameters={},
        )
        assert p.validate(empty) is False
```

运行测试：

```bash
conda activate geometric
python -m pytest tests/test_random_screening_plugin.py -v
```

---

## 8. 完整开发 Checklist

每次开发新插件时，按这个清单逐项检查：

| # | 检查项 | ✔ |
|---|--------|---|
| 1 | 确定 `plugin_type`（属于哪个 Stage） | ☐ |
| 2 | 确定 `plugin_id`（唯一，小写+连字符） | ☐ |
| 3 | 创建目录 `plugins/<stage>/<plugin_id>/` | ☐ |
| 4 | 编写 `__init__.py`，继承 `BasePlugin` | ☐ |
| 5 | 设置 6 个元数据字段（id, name, version, type, inputs, outputs） | ☐ |
| 6 | 实现 `initialize()` — 读取配置 | ☐ |
| 7 | 实现 `validate()` — 检查输入 | ☐ |
| 8 | 实现 `run()` — 核心逻辑 + 正确的 Artifact 包装 | ☐ |
| 9 | 实现 `postprocess()`（即使只是 `return result`） | ☐ |
| 10 | 在 `plugins.yaml` 中配置新插件 | ☐ |
| 11 | 运行 `PluginManager.discover()` 确认被发现 | ☐ |
| 12 | 运行全管线验证 `run_pipeline.py --gene EGFR` | ☐ |
| 13 | 编写测试文件 `tests/test_<name>_plugin.py` | ☐ |
| 14 | 运行 `pytest tests/ -v` 确认所有测试通过 | ☐ |

---

## 9. 常见问题排查

### ❌ 插件没被发现

- 检查目录路径是否正确：`plugins/<stage>/<plugin_id>/__init__.py`
- 检查类是否继承了 `BasePlugin`
- 检查 `plugin_id` 是否和目录名一致
- 删除所有 `__pycache__` 后重试

### ❌ "Plugin not found" 错误

- 检查 `configs/plugins.yaml` 中 `plugin_id` 拼写是否正确
- 运行 `PluginManager.discover()` + `list_by_type()` 确认已注册

### ❌ validate 返回 False 导致 Stage 被跳过

- 检查 `input.target` 中是否有你需要的上游 Stage
- 检查上游是否真的产出了你要求的 Artifact 类型
- 可以在 `validate()` 中加 `logger.debug()` 打印具体原因

### ❌ Artifact 数据为空或类型不对

- 用 `input.target["stage_name"].outputs.keys()` 查看可用的 Artifact 类型
- 确认 `supported_inputs` 中列出的类型在上游确实产出

### ❌ 修改代码后行为没变化

- **必须**清除 `__pycache__`：
  ```bash
  find . -name "__pycache__" -type d -exec rm -rf {} +
  ```
- 或用 `python -B` 运行（禁止 .pyc 缓存）

---

> 📚 DI-2 Plugin Development Guide · 2026-07-19 · Happy building! 🚀
