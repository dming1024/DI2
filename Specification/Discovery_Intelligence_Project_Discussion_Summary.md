# Discovery Intelligence（DI）项目讨论纪要

> 本文档根据当前对话整理，作为 DI-2 软件设计工作的项目背景记录。

------------------------------------------------------------------------

# 1. 项目定位

Discovery Intelligence（DI）不是单一工具，而是一套 AI
驱动的药物发现平台。

长期路线：

    DI-1
    Workflow Pipeline

    ↓

    DI-2
    Plugin-based Pipeline

    ↓

    DI-3
    Discovery Planner

    ↓

    DI-4
    Discovery Intelligence

当前开发目标冻结为 **DI-2**。

------------------------------------------------------------------------

# 2. DI-2 的定位

DI-2 不增加新的算法。

DI-2 的目标：

-   Plugin 化
-   Workflow 解耦
-   配置驱动
-   标准接口
-   可维护
-   可扩展

不是：

-   Agent
-   Planner
-   Memory
-   Dynamic Planning
-   LLM Orchestration

这些全部属于 DI-3。

------------------------------------------------------------------------

# 3. Architecture Freeze

双方确认：

DI-2 架构冻结。

以后如果想到更好的设计：

不修改 DI-2。

记录到 DI-3。

------------------------------------------------------------------------

# 4. Workflow（固定）

    Target Assessment

    ↓

    Structure Preparation

    ↓

    Pocket Detection

    ↓

    AI Screening

    ↓

    Docking

    ↓

    ADMET

    ↓

    Ranking

    ↓

    Report

Workflow 顺序固定。

------------------------------------------------------------------------

# 5. Plugin 思想

Workflow 不知道具体算法。

例如：

Screening

可以切换：

-   GraphDTA
-   DrugBAN
-   MolTrans

Docking：

-   AutoDock Vina
-   Gnina

ADMET：

-   ADMET-AI

Workflow 不需要修改。

------------------------------------------------------------------------

# 6. Repository 建议

    di2/

    configs/

    core/

    workflow/

    plugins/

    tests/

    docs/

    logs/

    cache/

------------------------------------------------------------------------

# 7. Plugin Interface

统一生命周期：

-   initialize()
-   validate()
-   run()
-   postprocess()
-   cleanup()

统一输入：

PluginInput

统一输出：

PluginResult

------------------------------------------------------------------------

# 8. Workflow Engine

职责：

-   调度 Workflow
-   加载配置
-   调用 Plugin
-   保存结果
-   更新 Context

Workflow 不直接调用算法。

------------------------------------------------------------------------

# 9. Plugin Manager

负责：

-   插件发现
-   注册
-   加载
-   校验
-   生命周期管理

------------------------------------------------------------------------

# 10. Configuration

采用 YAML。

建议：

-   global.yaml
-   workflow.yaml
-   plugins.yaml
-   logging.yaml
-   cache.yaml

------------------------------------------------------------------------

# 11. Logging

统一结构化日志。

推荐字段：

-   workflow_id
-   plugin_id
-   stage
-   timestamp
-   level
-   message

------------------------------------------------------------------------

# 12. Cache

缓存中间结果。

以 workflow_id 为索引。

------------------------------------------------------------------------

# 13. Plugin 分类

Assessment

-   Expression
-   Mutation
-   Dependency
-   Clinical
-   Safety

Screening

-   GraphDTA
-   DrugBAN
-   MolTrans

Docking

-   AutoDock Vina
-   Gnina

ADMET

-   ADMET-AI

Ranking

Report

------------------------------------------------------------------------

# 14. API

建议：

POST /workflows

GET /workflows/{id}

GET /results/{id}

GET /reports/{id}

------------------------------------------------------------------------

# 15. Testing

包括：

-   Unit Test
-   Integration Test
-   Regression Test
-   End-to-End Test

------------------------------------------------------------------------

# 16. Coding Style

Python 3.11+

PEP8

Type Hint

Docstring

Workflow 不包含算法实现。

------------------------------------------------------------------------

# 17. 文档规划

用户希望最终维护一份：

    DI2_Development_Specification_v1.0.md

要求：

-   架构冻结
-   全文术语统一
-   可以直接指导开发
-   不是一边设计一边修改

由于聊天长度限制，最终规范需逐步生成。

------------------------------------------------------------------------

# 18. 后续计划

1.  完成完整 SDS（Software Design Specification）
2.  实现 DI-2 Core Framework
3.  Plugin Migration
4.  Workflow Validation
5.  Release DI-2 v1.0
6.  开始设计 DI-3 Discovery Planner

------------------------------------------------------------------------

# 结论

本轮讨论形成的核心共识：

-   DI-2 是工程重构，而非算法创新。
-   Workflow 固定，Plugin 可替换。
-   采用统一 Plugin Interface。
-   架构冻结，不引入 DI-3 概念。
-   最终目标是形成一份完整的软件设计规范（SDS），作为 Discovery
    Intelligence 平台的开发蓝图。
