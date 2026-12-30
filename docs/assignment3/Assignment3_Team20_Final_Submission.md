# System Analysis and Design — Group Project Assignment 3
# World Builder (C2.122): Design Refinement, Implementation & Final Submission

- **Course**: System Analysis and Design (2026–2027, 1st Semester) — Part III: Design Refinement and Implementation
- **Team**: Team 20 — 张昊 (2452770)、冉晋臣 (2452775)、宋博文 (2453953)
- **Repository**: <https://github.com/misaka15135/world_builder>
- **Evolution Baseline**: Part II / Assignment 2 (`4dcebc9`) → Part III Presentation (`simplification4class`, C2.121) → Post-Presentation Refinement (`feat/c2-122-resilience-downstream`, **C2.122**)
- **Submission Date**: 2026-12-31 (Canvas Deadline: 2027/01/01 19:00)

---

## 1. Summary / 项目摘要 (~500 Words, Bilingual)

### English Summary

**World Builder** is a natural-language-driven, multi-agent 3D scene authoring system that translates spatial descriptions into editable, geometrically verified 3D scenes stored in a unified source representation (**WIR-C2**, right-handed East-North-Up meters) and exports them to real downstream game environments. Since **Part II (Assignment 2)**—where our design centered on a fixed single-user `A → B → C → D → E → F` pipeline (`4dcebc9`) demonstrated on small style studies—Team 20 has continuously refined the architecture and working prototype through our class presentation (**C2.121**) and our post-presentation engineering release (**C2.122**).

Between Part II and our Week 15/16 presentation (**C2.121**), we refactored the system into four modular application services (**User Management, Project Management, Scene Creation, and Resource Management**) behind a strictly typed **HTTP v2 API** (`spec/openapi.json` and `spec/studio/openapi.json`), supporting both a local Windows desktop workbench and a LAN/Tailscale-accessible **Studio mode** with per-member API credential isolation and single-writer project leases. We validated the working system on multi-turn bookstore refinement with live **Unity 6000.3.24f1 (glTFast 6.20.0)** import/reopen (`16.000 × 8.773 × 14.000 m`), campus-scale site planning (**青禾综合学校**, entry-first siting with 8 walkways), and multi-storey library interior retrofitting.

During the in-class Q&A, the instructor pointed out two structural weaknesses in our architecture: (1) an idealized sequential pipeline suffers from **error cascading** when an upstream mistake propagates silently down the chain, and (2) exporting only static meshes leaves the system disconnected from **downstream game workflows** rather than operating as a practical tool. Before final submission, we engineered and verified **C2.122** to directly address both points:
- **Fault-Tolerant State Machine (`wb/resilience.py`)**: We introduced zero-LLM deterministic **Stage Gates** (`A_INTENT`, `D_LAYOUT`, `E_BUILD`), stage rollback snapshots, and a bounded **L1/L2/L3 escalation policy** (bounded local retry ≤ 2 → root-cause upstream backtrack locking passed objects → oscillation circuit breaker degrading unsolvable local items into `Manifold3D`-valid WIR conflict placeholders). In a 4-case offline fault-injection benchmark modeled on our real failures (including the `t12` oscillation case), C2.122 raised usable scene rate from **0% to 100%**, cut wasted LLM calls by **92.5%** (40 → 3), and preserved **92.86%** of valid objects.
- **Dual Real Game Downstream Exporters (`wb/unity_bundle.py`, `wb/minecraft.py`)**: From the same WIR-C2 source, users can now export (a) a **Unity Semantic Assembly Bundle (`.zip`)** pairing `scene.glb` with `scene.semantics.json` (rooms, colliders, NavMesh roles, spawn points, placeholders) and an auto-generated Unity Editor script (`WorldBuilderAutoSetup.cs`) supporting **non-destructive incremental sync by `objectId`**, and (b) a **Minecraft Java Sponge v3 (`.schem`)** schematic with vectorized voxelization, automatic doorway/aisle clearance checks, and `objectId` loss reverse-mapping.

Today, World Builder C2.122 is a working, locally runnable (plus Windows portable `.exe` smoke-tested) prototype backed by reproducible PoC evidence. Our key takeaway from Part III is that reliable agentic systems depend not on deeper LLM chains, but on **deterministic harnesses, explicit stage invariants, graceful partial degradation, and semantic downstream contracts**.

### 中文核心摘要

**World Builder** 是一个自然语言驱动的多智能体三维场景创作工具，以 **WIR-C2**（右手东-北-上米制）作为唯一可编辑源数据，并面向真实游戏生态交付可用场景。自 **Part II（Assignment 2）** 的固定单机 A–F 线性原型（`4dcebc9`）以来，Team 20 经历了两阶段关键演进：
1. **Part II → 课堂答辩（C2.121）**：重构为四大应用服务与强类型 HTTP v2 接口，落地单主机桌面 / Tailscale 私有组网工作室双模式（成员凭据隔离、单写者编辑权租约），并完成了书店三轮连续修改与 Unity 6000.3.24f1 实机导入读回、青禾综合学校校园规划（先留入口、再排 8 条步道）及图书馆分层室内改造实测。
2. **答辩反馈落地 → 最终提交（C2.122）**：直接响应课堂答辩老师指出的“线性串联易误差级联”与“缺少真实下游工具闭环”两大问题，实装了**带确定性门禁、L1/L2/L3 归因回退与白模降级占位的容错状态机**（故障注入对比显示场景可用率 `0% → 100%`、无效模型调用减少 `92.5%`），并打通 **Unity 语义装配包（含按 `objectId` 非破坏性增量同步脚本）** 与 **Minecraft Java Sponge v3 (`.schem`)（含体素化通道净空检测与损失反查）** 一源双端真实下游。

---

## 2. Refined Design / 精化系统设计

### 2.1 Updated Logical Architecture / 逻辑架构（含 C2.122 容错状态机与双下游适配层）

系统采用“四子系统应用服务 + 确定性容错调度内核 + WIR-C2 单一权威源 + 多端语义适配器”的分层逻辑架构：

```mermaid
flowchart TB
    subgraph UI["Presentation Layer (Web / Desktop Workbench)"]
        WB["Browser / WebView2 Workbench (Three.js Preview, Inspector, Activity & Export Modal)"]
    end

    subgraph HTTP["API Boundary (FastAPI HTTP v2 + Pydantic Strict Contracts)"]
        API["/api/v2/session · settings · projects · delivery · scene · jobs · resources · sources · skills · assets"]
    end

    subgraph APP["Four Application Services (wb/application/)"]
        S1["UserManagement\n(Session, Model/Blender Probe, Per-Member Secrets)"]
        S2["ProjectManagement\n(Catalog, Single-Writer Lease, Delivery Service)"]
        S3["SceneCreation\n(JobController, CreationFlow, Candidate Diff/Undo)"]
        S4["ResourceManagement\n(Knowledge RAG, Skill Verification, Asset Library)"]
    end

    subgraph CORE["C2.122 Deterministic Kernel & WIR Authority"]
        RES["ResilienceController & GateValidator (wb/resilience.py)\nStage Gates · L1/L2/L3 Escalation · Snapshots · Placeholders"]
        MAS["MAS Agents (A/B/C/D/E/Q/F)\nLLM Reasoning + Typed Tool Actions"]
        WIR["WIR-C2 Authoritative Store + Manifold3D SceneCheck\n(RH ENU Meters, Immutable Revision Commits)"]
    end

    subgraph DOWN["Multi-Target Downstream Adapters (Single Source -> Multiple Engines)"]
        GLB["GLB 2.0 (wb/export.py)"]
        OBJ["OBJ-1 (wb/obj.py)"]
        UNITY["Unity Semantic Bundle .zip (wb/unity_bundle.py)\nscene.glb + scene.semantics.json + WorldBuilderAutoSetup.cs"]
        MC["Minecraft Sponge v3 .schem (wb/minecraft.py)\nGzipped NBT + Clearance Check + objectId Loss Map"]
    end

    WB <--> API
    API --> S1 & S2 & S3 & S4
    S3 --> RES
    RES <--> MAS
    RES --> WIR
    S2 --> WIR
    S4 --> WIR
    S2 --> GLB & OBJ & UNITY & MC
```

### 2.2 Fault-Tolerant State Machine (Addressing Cascade Failure) / 防误差级联容错状态机

针对课堂答辩老师指出的“先做这个再做那个，出错了就会一直出错”问题，C2.122 将原本的单向串行流水线重构为**带前置确定性门禁、跨层归因回退与熔断降级的状态机**（实现于 `wb/resilience.py` 并集成至 `wb/tasks.py` 与 `wb/checkpoint.py`）：

```mermaid
stateDiagram-v2
    [*] --> A_INTENT: 自然语言需求
    A_INTENT --> GateA: 零LLM门禁(尺寸/面积)
    GateA --> A_INTENT: 拦截重写
    GateA --> B_SITE: 通过 + 快照 S_A

    B_SITE --> D_LAYOUT: 场地/水陆 + 快照 S_B
    D_LAYOUT --> GateD: 零LLM门禁(容量/水陆/通道)
    GateD --> D_LAYOUT: L1 同层自愈(<=2次)
    GateD --> B_SITE: L2 回退 B_SITE(锁已通过项)
    GateD --> E_BUILD: 通过 + 快照 S_D

    E_BUILD --> GateE: 包络/净空/覆盖校验
    GateE --> E_BUILD: L1 自愈(<=2次)
    GateE --> D_LAYOUT: L2 回退 D_LAYOUT(锁已通过项)
    GateE --> L3_PLACEHOLDER: L3 熔断降级(WIR白模占位)
    GateE --> F_REVIEW: 通过 + 快照 S_E
    L3_PLACEHOLDER --> F_REVIEW: 保留80%+场景交付人工裁决

    F_REVIEW --> [*]: 用户确认 -> 提交 WIR-C2
```

### 2.3 Deployment & Technology Architecture / 部署与技术架构

沿用课堂展示的 **Windows 单主机 + 浏览器客户端 + Tailscale 私有组网** 轻量部署模式（免去租用云 GPU/应用服务器成本，成员电脑无需安装 Blender 即可通过 WebGL2 浏览器访问），并在主机侧统一维护项目、凭据与下游导出：

```mermaid
flowchart LR
    subgraph Client["Member Devices (WebGL2 Browser)"]
        B1["Member A Browser (Writer Lease)"]
        B2["Member B Browser (Read-Only Viewer)"]
    end

    subgraph Net["Private Overlay Network"]
        TS["Tailscale / LAN HTTPS\n(Direct P2P or Relay)"]
    end

    subgraph Host["Single-Process Studio / Desktop Host (Windows 11 x64)"]
        SRV["FastAPI + Uvicorn (HTTP localhost / HTTPS :8443)"]
        AUTH["Session & Workspace Guard (Bearer + X-WB-Context)"]
        FS["Authoritative Storage\n(WIR-C2 Projects, Assets, Knowledge, Snapshots)"]
        CRED["Windows Credential Manager\n(Per-Member & Per-Host API Keys)"]
        BLD["Optional Local Blender 4.5 (Sandboxed Subprocess)"]
    end

    subgraph Ext["External Model API & Downstream Game Engines"]
        LLM["DeepSeek / OpenAI-Compatible HTTPS API"]
        UE["Unity 6000.3+ (glTFast + WorldBuilderAutoSetup.cs)"]
        MCJ["Minecraft Java 1.21+ (WorldEdit / Axiom .schem)"]
    end

    B1 & B2 --> TS --> SRV
    SRV --> AUTH --> FS
    SRV --> CRED
    SRV --> BLD
    SRV -- "Authorized Prompts" --> LLM
    SRV -- "Verified Bundles" --> UE & MCJ
```

- **技术栈选型与权衡**：后端采用 Python 3.12/3.13 + FastAPI + Pydantic v2（严格封闭输入模型）+ NumPy + Manifold3D（闭合实体与精确几何校验）；前端采用 ES Modules + Three.js（WebGL 2 本地交互预览）+ esbuild；接口契约由 OpenAPI 3.1 自动同步至前端 `ui/routes.json`；所有下游导出器（GLB 2.0、OBJ-1、Unity 语义包、Minecraft Sponge v3 `.schem`）均为纯 Python 实现，**服务端零重型引擎依赖即可完成转换与离线读回校验**。

### 2.4 Key Design Decisions, Rationale & Alternatives (ADR) / 关键设计决策与权衡

| 编号 | 关键决策 | 采纳方案 | 备选方案与放弃原因 | 架构权衡（NFR） |
|---|---|---|---|---|
| **ADR-1** | 源数据与平台解耦 | 以 **WIR-C2** 为唯一权威源数据，通过独立验证适配器派生下游文件 | 让 LLM 直接生成 GLB/Blender 脚本或 Unity Prefab（放弃：无法跨引擎复用、局部修改极易破坏全局、难以进行确定性几何检验） | 增加一次快速格式转换开销（70ms–1.8s），换取可编辑性、修订回溯与一源多端扩展性 |
| **ADR-2** | 应对 MAS 误差级联 | **确定性 Stage Gate + L1/L2/L3 分级容错状态机 + WIR 白模降级占位** | ① 增加更多反思 LLM 轮次（放弃：成本线性增长且如 `t12` 实测仍可能振荡死循环）；② 单件报错直接中断整场（放弃：已完成的 80%+ 场景作废，工具可用性极差） | 允许不可解局部以“带冲突说明的合法白模占位”交付人工裁决，换取端到端高可用率与成本可控 |
| **ADR-3** | 下游工具化落地 | **双真实游戏下游**：Unity 语义装配包（`GLB + semantics.json + 按 objectId 非破坏性增量同步 C#`）+ Minecraft `.schem`（含通道净空反查） | ① 仅导出静态 GLB/OBJ（放弃：丢失房间/碰撞/通道语义，下游仍需大量手工装配）；② 自研简易网页游戏引擎（放弃：无法替代真实游戏生态，难以落地为生产力工具） | 服务端保持轻量零引擎依赖，通过语义清单 + 极轻 Editor 脚本把装配自动化桥接到真实引擎 |
| **ADR-4** | 协作并发与组网部署 | 单进程 Windows 主机 + Tailscale/LAN HTTPS + 单项目单写者编辑权租约（`X-WB-Context` 防旧页误写） | 云端分布式微服务 + 多人实时 CRDT 协同（放弃：3D 网格与 Manifold CSG 并发合并复杂度超出当前阶段，且增加云主机运维与密钥托管风险） | 牺牲同项目多人同时写入，换取强一致性、零云端硬件成本与成员 API 密钥本地隔离安全 |

### 2.5 Change Log Since Part II / 自 Part II (Assignment 2) 以来的设计演进日志

| 阶段 / 版本 | 核心演进内容 | 驱动原因与决策依据 |
|---|---|---|
| **Part II / Assignment 2 (`4dcebc9`)** | 固定 A–F 流程、单栋/风格样例（`style042_delivery`）、初版任务图与 WIR 0.1 | 验证自然语言到结构化三维表示的可行性 |
| **C2.21 (`7033d88`)** | 空间关系前置分析、确认修改共享、分组建造与逐项复核、断点恢复 | 解决多题材模板错配、单栋失败导致整场中断问题 |
| **C2.110 (`6da6cc3`)** | 自然语言限定范围局部精修、候选对比与撤回、响应式新版工作台 | 从“一次性生成”演进为“可连续局部迭代修改” |
| **C2.116 (`313f0af`)** | 多层建筑、选楼建室内、窗景采光改造、可步行地图与 33 个内置示例 | 从外部体量拓展至可进入、可漫游的分层室内空间 |
| **C2.121 (`78323cd`，答辩演示版)** | 重构为 HTTP v2 四大应用服务、上线局域网/Tailscale 工作室模式、校园级规划（青禾综合学校）与 Unity 6000.3.24f1 实机导入 | 支撑多成员协作、大尺度场景验证与接口强契约约束 |
| **C2.122（答辩后精化，本提交）** | **① 实装防级联容错状态机**（Stage Gate + L1/L2/L3 归因回退与 WIR 白模占位 + 阶段快照 + 故障注入 PoC）；**② 实装双真实下游**（Unity 语义装配增量同步包 + Minecraft `.schem` 体素化净空/损失反查 + API/UI 集成 + UI 混合字体修复 + 便携可执行打包） | **直接响应课堂答辩老师指出的“串联架构误差级联”与“缺少真实下游工具闭环”两条核心意见** |

---

## 3. Prototype and PoC / 原型与概念验证说明

### 3.1 Repository, Portable Build & Run Instructions / 仓库、便携包与运行指南

- **GitHub 仓库**：<https://github.com/misaka15135/world_builder>
- **最终分支与 PR**：`feat/c2-122-resilience-downstream`（PR #2 → `simplification4class`，基于 C2.121 `78323cd`）
- **Windows 便携可执行包**：`WorldBuilder-C2.122-win64.zip`（143.90 MB，已通过 `--smoke` 窗口冒烟测试退出码 `0`；完整解压保留 `_internal` 目录后双击 `WorldBuilder-C2.122.exe` 即可离线运行，**无需安装 Python、Node.js、Blender 或配置模型 API 密钥**即可体验 33 个内置示例与全部四种下游导出）。

#### 源码启动工作台（桌面 / 浏览器 / 工作室试用）
```powershell
git fetch origin
git switch feat/c2-122-resilience-downstream
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest ruff
npm.cmd ci
npm.cmd run build

# 1) 个人浏览器模式（本机访问，无需额外桌面运行时）
.\Start.cmd --browser

# 2) 工作室多人试用模式（创建两个试用账号，浏览器访问 http://127.0.0.1:8443/）
$Root = Join-Path $env:LOCALAPPDATA 'WorldBuilderStudio-Trial'
.\tools\Start-Studio.ps1 -DataRoot $Root -Action add-user -Username demo_writer
.\tools\Start-Studio.ps1 -DataRoot $Root -Action add-user -Username demo_viewer
.\tools\Start-Studio.ps1 -DataRoot $Root
```

#### 一键复现 C2.122 两项核心离线 PoC 与自动化测试
```powershell
# 1. 防误差级联容错状态机 4 组故障注入对比实验（生成 spec/reviews/C2.122-resilience-poc.json）
.\.venv\Scripts\python.exe -X utf8 -m tools.resilience_poc

# 2. 一源四端双真实下游导出与通道反查实验（生成 spec/reviews/C2.122-downstream-poc.json）
.\.venv\Scripts\python.exe -X utf8 -m tools.downstream_poc

# 3. 核心回归测试与接口契约检查
.\.venv\Scripts\python.exe -m pytest tests/test_resilience.py tests/test_downstream_export.py tests/system/test_http_v2.py tests/unit/test_workspace_boundaries.py -q
.\.venv\Scripts\python.exe -X utf8 -m tools.api_contract --check
npm.cmd test
```

### 3.2 Implementation Coverage & Explicit Boundaries / 实现覆盖范围与明确边界

| 维度 | 当前实现已覆盖（Covered） | 明确未覆盖范围（Left Out / Boundaries） |
|---|---|---|
| **场景生成与连续局改** | 自然语言整场规划（单室/多层建筑/校园/聚落）、选区或描述定位修改、候选对比/撤回/正式提交 | 不覆盖交通流、水流物理、结构破坏或 NPC 行为逻辑模拟 |
| **容错与防级联 (C2.122)** | 确定性 A/D/E 阶段门禁、L1 限次自愈、L2 根因跨层回退（带锁）、L3 振荡熔断与合法 WIR 白模占位、阶段快照、任务报告可视化及离线故障注入基准 | 容错内核已接入 `Scheduler` / `Checkpoint` 与报告界面，但尚未全面替换 `wb/creation.py` 及 `urban/`/`composition/` 下全部历史子流程分支；尚无 D 阶段鼠标拖拽白盒编辑 |
| **真实下游工具链 (C2.122)** | WIR-C2 ZIP 迁移、GLB 2.0、OBJ-1、**Unity 语义装配包（自动挂碰撞/NavMesh/按 `objectId` 增量同步 C# 脚本）**、**Minecraft Sponge v3 `.schem`（体素化通道净空检测与 `objectId` 损失反查）** | 暂不支持 Unreal 原生 `.uasset` 或实时 Socket 双向同步；C2.122 两项新下游目前完成二进制/NBT/ZIP/GLB/JSON 离线读回校验，未在 CI 本机启动 Minecraft 客户端自动粘贴实走 |
| **协作与部署** | 本地桌面、单进程局域网 HTTPS 工作室、成员凭据隔离、单写者编辑权租约、`X-WB-Context` 防旧页误写 | Tailscale 跨异机完整业务联调、多机集群部署与同项目多人并发实时编辑暂未覆盖 |

---

## 4. PoC Evaluation / 概念验证与实测评估

### 4.1 PoC-1（C2.122 答辩后新增）：防误差级联容错状态机故障注入对比

- **核心设计问题与假设**：引入“零 LLM 确定性 Stage Gate + L1/L2/L3 归因回退与白模占位”后，能否在不依赖昂贵多轮 LLM 反思的前提下阻断上游误差级联、消除振荡循环（如 `t12`），并在不可解冲突下保留 80%+ 可用场景？
- **评估方法**：通过 `tools/resilience_poc.py` 构造 4 组对应项目真实历史故障的离线注入用例，对比 **Baseline（原线性串联无门禁流程）** 与 **C2.122 容错状态机**；在用例 C4 中对降级物化的真实 WIR-C2 占位场景运行完整 `Manifold3D SceneCheck` 验证几何合法性。
- **实测结果**（证据文件：`spec/reviews/C2.122-resilience-poc.json`）：

| 故障注入场景 | Baseline（原线性流）结果 | Baseline 无效调用 | C2.122 拦截/处理动作 | C2.122 无效调用 | 对象保留率 | 场景可用 |
|---|---|---:|---|---:|---:|:---:|
| **C1 地块容量溢出** (`plot_overflow`) | 脏数据流入 E，构建反复失败后整场中止 | 7 | `D_LAYOUT` 门禁 0.03ms 拦截 → L1 扩宽地块修复 | **0** | 3/3 (100%) | ✅ |
| **C2 水陆错位** (`water_land_conflict`) | 4 轮视觉复核后被 F 拒收，未移出水域 | 12 | `D_LAYOUT` 门禁拦截 → **L2 归因回退 `B_SITE`**，锁定 `pier_01`/`market_01` | **1** | 3/3 (100%) | ✅ |
| **C3 振荡死循环** (`oscillation_loop`) | 反复修改同一栋楼耗尽重试，停在 `incomplete_checks` | 15 | 首次 L2 回退 → 二次检测到相同失败签名 → **L3 熔断降级白模占位** | **1** | 4/5 (80%) | ✅ |
| **C4 不可解局部冲突** (`partial_degradation_wir`) | 单一吊灯净空冲突导致整个研究室构建作废 | 6 | L1 自愈 1 次后触发 **L3 降级**，物化合法 `item_placeholder` 并通过 `SceneCheck` | **1** | 16/17 (94.1%) | ✅ |
| **汇总指标（4 案合计）** | **场景可用率 0.0% / 对象保留率 0.0%** | **40 次** | **场景可用率 100.0% / 全部阻断级联** | **3 次 (−92.5%)** | **92.86%** | **4/4** |

- **对架构决策的启示**：把空间容量、水陆与净空约束下沉为 `< 0.1 ms` 的确定性本地门禁，远比依赖 LLM 自我反思更稳健、更省钱；L3 白模占位则将失败体验从“整场崩盘”转变为“局部告警 + 人工精准微调”。

### 4.2 PoC-2（C2.122 答辩后新增）：一源多端双真实游戏下游验证

- **核心设计问题与假设**：同一份 WIR-C2 源文件能否在无重型引擎依赖下，稳定导出 **Unity 语义装配包** 与 **Minecraft Java `.schem`**，实现 100% 离线读回核验，并精准反查体素离散化引起的通道遮挡？
- **评估方法**：通过 `tools/downstream_poc.py` 对 4 个不同复杂度的真实内置场景（研究室 `lab`、河谷景观 `landscape`、精细建筑 `architecture`、206 对象星港 `parametric_aster`）执行四格式导出与读回校验，并向 `lab` 南门通道注入低垂吊灯反例（`lamp_low_counterexample`）。
- **实测结果**（证据文件：`spec/reviews/C2.122-downstream-poc.json`）：

| 内置 WIR-C2 场景 | 对象数 | GLB 2.0 (耗时) | Unity 语义包 `.zip` (节点/出生点/耗时) | Minecraft `.schem` (方块尺寸/非空方块/调色板/耗时) | 四端读回校验 |
|---|---:|---|---|---|---|
| **lab**（研究室） | 16 | 402 KB (80.5 ms) | 120 KB · 16 节点 / 1 出生点 (109.0 ms) | 9×6×7 · 160 方块 / 5 类 (71.3 ms) | ✅ 全部通过 |
| **landscape**（河谷景观） | 15 | 6.66 MB (602.2 ms) | 758 KB · 15 节点 / 1 出生点 (911.8 ms) | 160×12×120 · 14,244 方块 / 6 类 (985.2 ms) | ✅ 全部通过 |
| **architecture**（精细建筑） | 13 | 12.40 MB (1.28 s) | 1.35 MB · 13 节点 / 1 出生点 (1.88 s) | 76×17×66 · 12,021 方块 / 4 类 (1.61 s) | ✅ 全部通过 |
| **parametric_aster**（星港） | 206 | 2.72 MB (638.2 ms) | 495 KB · 206 节点 / 70 室 (797.8 ms) | 14×10×20 · 1,509 方块 / 9 类 (793.2 ms) | ✅ 全部通过 |

- **关键发现**：
  1. 通道反查检测器不仅精准定位到注入的 `lamp_low_counterexample` 侵入 `south_door_aisle` 共 **8 格**（方块坐标 `[3,1,3]..[4,2,3]`），还真实捕获了原 `lab` 中 `chair_02` 在 1 米方块取整后边缘擦入通道 **2 格**，直接印证了导出侧显式损失反查的工程价值。
  2. 性能实测发现初版纯 Python 逐体素 VarInt 编码在大场景上耗时超 30s，经 NumPy 分桶向量化与 `palette < 128` 单字节快速路径优化后，32 万三角面的 `architecture` 场景体素化 + NBT 读回降至 **1.61 s**。

### 4.3 PoC-3（C2.121 课堂演示验证）：书店连续修改、校园规划、室内改造与 Unity 实机导入

- **书店连续修改与 Unity 6000.3.24f1 实机导入**：在工作台完成一次 DeepSeek 生成与三次连续局部修改后，使用 Unity 6000.3.24f1 + glTFast 6.20.0 导入同一 GLB，展开层级、保存并重开，场景包围尺寸 `16.000 × 8.773 × 14.000 m` 及渲染器数量前后完全一致。
- **大型场景与室内改造验证**：以“帮我设计一所学校”生成 **青禾综合学校**（193×144 m，7 栋建筑、2 处运动场、8–9 条步道，边界计算容差 1 mm，并复核 Unity 145 节点 / 134 网格实例导入）；选中校园图书馆完成一、二层室内改造与实际座位落位核对。
- **工作室迁移与 F 代理越界拦截**：Windows 主机与 VMware 浏览器双账号完成停机恢复与编辑权交接；校园屋顶改色意外波及入口雨篷时，审查代理 F 成功识别并驳回该候选。
- **便携可执行冒烟与自动回归**：`WorldBuilder-C2.122.exe --smoke` 退出码 `0`（Windows 凭据 / WebView2 / WIR-C2 / Components-1 / Relief-1 GEOS / FixtureStock-1 全部通过）；新增容错与双下游单测、HTTP v2 系统测试、59 项前端测试及 `ruff` 全部通过。

---

## 5. Progress toward the Production System / 迈向生产系统的进度与路线图

### 5.1 Current Maturity Matrix / 当前完成度评估

| 生产级能力域 | 当前成熟度 | 已完成能力 | 迈向生产系统的核心缺口 |
|---|---|---|---|
| **源数据与几何真值校验** | 85% | WIR-C2 权威模型、Manifold3D 闭合/碰撞校验、修订与阶段快照 | 大尺度世界分块流式加载（Chunk Streaming）与持久化几何缓存 |
| **容错多代理编排 (MAS)** | 70% | A–F 角色分工、HTTP v2 异步任务、C2.122 容错状态机与离线故障注入验证 | 将 `GateValidator` 统一接管 `wb/creation.py` 及所有历史子流程；新增 D 阶段可视化白盒拖拽编辑 |
| **真实游戏下游工具链** | 65% | GLB/OBJ + Unity 语义装配增量同步包 + Minecraft `.schem` 通道反查 | 封装为可发布的 Unity UPM Package / Blender Add-on 实时桥接，补充光照烘焙与动态触发器契约 |
| **协作部署与运维** | 60% | 单主机 HTTPS / Tailscale 组网架构、单写者租约、凭据隔离、便携 `.exe` 打包 | 跨物理设备真实网络联调、企业级认证/RBAC、可水平扩展的 Worker 任务队列 |
| **代码库架构卫生** | 50% | 清晰的应用服务层 (`wb/application/`) 与封闭 HTTP v2 契约 (`wb/http/`) | `wb/` 根目录平铺 160+ 场景特化模块，需按统一约束原语与 Skill 插件注册表收敛重构 |

### 5.2 Practical Plan toward Production / 分阶段工程演进计划

1. **Phase 1（1–2 个月：架构收敛与容错全量接入）**：将 `wb/` 下 160+ 平铺模块收敛为 `Constraint Primitives + Skill Registry`，把 C2.122 `ResilienceController` 设为所有生成流程的统一调度门禁，并在前端补齐 D 阶段 2D/3D 白盒拖拽交互。
2. **Phase 2（2–3 个月：游戏引擎 Live Bridge 与无头工具化）**：将 `WorldBuilderAutoSetup.cs` 打包为标准 Unity UPM 插件（支持从本地 HTTP v2 拉取修订一键热更新），并暴露标准 CLI / MCP Server 接口让外部游戏研发管线或 Agent 可无头调用。
3. **Phase 3（3–6 个月：多机协作与实机闭环验收）**：完成跨物理机 Tailscale/LAN 联调、引入对象存储与独立建模 Worker，并在 CI 节点补齐 Unity / Minecraft Java 实机自动加载回归。

---

## 6. Agentic Development Reflection / 智能体辅助开发与 Harness Engineering 反思

### 6.1 How Agentic Development Was Used / 开发与验证实践
整个 Part III 的实现本身就是一次完整的 **Agentic Development** 实践：我们利用编码代理完成了从 Part II 原型到 C2.121/C2.122 的多轮演进（参数化建造、多层室内、Three.js 交互预览、HTTP v2 重构、C2.122 容错状态机与双真实下游导出），并建立了严格的审查与自动化验证闭环（`ruff` + `pytest` + 前端 `node --test` + `tools.api_contract --check` + `Manifold3D` 几何校验 + Windows 便携版 `--smoke` 启动验收）。

### 6.2 What Worked vs. What Did Not / 有效经验与真实教训
- **有效做法（What Worked）**：
  1. **强契约防漂移**：封闭的 Pydantic 请求模型自动生成 OpenAPI 与前端 `ui/routes.json`，编码代理修改前后端接口时不会出现隐性字段错位。
  2. **离线可复现测试集与故障注入**：用固定 WIR 示例与离线 PoC 脚本验证几何、导出和容错逻辑，大幅缩短反馈周期并避免无谓消耗模型 API 费用。
  3. **阶段状态交接文档（`HANDOFF_C2_122.md`）**：在跨工具（Codex ↔ Antigravity）协作时，每完成一个阶段即落盘实测指标与文件清单，实现零上下文丢失的接力开发。
- **踩坑与教训（What Did Not Work）**：
  1. **测试条件不等于真实业务场景（课堂展示核心反思）**：Codex 能极快写出通过率 100% 的自动化测试，但**团队仍必须审视测试假设本身**——例如脚本校验了校园 8 条步道的**中心线**全部绕开了建筑，但要判断真人能否真正通行，还必须把**路宽**也算进去。
  2. **高频打补丁导致模块膨胀**：C2.21 → C2.121 迭代期间，面对具体题材缺陷倾向于不断新建独立 `.py` 文件，造成 `wb/` 根目录膨胀至 160+ 模块，增加了后续统一接入新机制（如全局 Stage Gate）的成本。
  3. **隐性环境与字体假设**：AI 代码引入了 Python 3.13 才有的 `ntpath.isreserved`（导致 Python 3.12 便携版启动报错，后经 `--smoke` 捕获并修复），以及 90 KB 子集字体在新增 UI 中文文案后产生混排回退（C2.122 已在 `ui/style.css` 修复）。

### 6.3 Harness Engineering Experience / Harness 工程体会
本项目最大的收获是：**无论开发期还是运行期，Harness（确定性护栏/脚手架）决定了智能体系统的下限与上限**。
- **开发期 Harness**：`api_contract` 契约锁、`Manifold3D` 实体真值检查与 `--smoke` 打包冒烟，让我们在 30 秒内抓住 AI 生成代码里的版本兼容错误和性能瓶颈，而不靠肉眼祈祷。
- **运行期 Harness**：C2.122 的 `ResilienceController` 本质上是面向多智能体运行时的 Harness——用零 LLM 硬门禁拦截脏数据、用签名去重掐断 `t12` 式振荡、用合法白模占位实现优雅降级，把“概率性的 LLM”包裹在“确定性的软件工程不变量”之中。

---

## 7. Open Issues and Risks / 未决问题与潜在风险

| 类别 | 问题描述 | 风险等级 | 现状与缓解措施 |
|---|---|---|---|
| **容错全流程接入与代码收敛** | C2.122 容错状态机已接入 `Scheduler`/`Checkpoint` 并通过离线 PoC 验证，但 `wb/` 根目录下 160+ 历史模块尚未全部迁移到统一门禁入口 | 高 | 核心引擎已解耦在 `wb/resilience.py`，后续按 Phase 1 逐步统一接入并收敛旧模块 |
| **系统方位推断误判** | 课堂展示遗留风险：系统偶发将代理自行设定的方位误作用户硬性要求 | 中 | 在 `spatialPlan` 中区分用户原文要求与代理建议，并用完整场景回归复测规则 |
| **主观美术与语义验收** | 几何尺寸与净空可由代码强验证，但建筑时代感、产业辨识度与审美仍需人工观察 | 中 | 保留正式/候选同视角对比与 Q 视觉复查，将产品定位收敛为“可玩语义白盒工具” |
| **下游实机自动化验证缺口** | 本机环境未装 Minecraft 客户端与 Unity 编辑器，C2.122 新下游验证止步于 NBT/ZIP/GLB/C# 读回校验 | 中 | 提供完整标准导入产物与指引，待在装有双引擎的机器上补充端到端实机录屏验收 |
| **跨设备组网与外部模型波动** | Tailscale 异机业务联调尚未完整执行；外部 LLM 限流、截断与计费波动影响生成稳定性 | 中 | 已做成员凭据隔离、人工确认门与 C2.122 门禁前置止损（−92.5% 无效调用） |

---

## 8. AI Tools Reflection / AI 工具使用与批判性评估

| AI 工具 | 在项目中的角色与贡献 | 优势 | 局限性与实际踩坑 | 批判性评估（质量/可靠性/可用性） |
|---|---|---|---|---|
| **DeepSeek API（运行期模型）** | 驱动 World Builder 内置 A–F 多智能体执行需求拆解、场地/建筑规划、局部精修与证据复核 | 性价比极高、中文空间意图理解好、支持结构化 JSON，适合低预算多轮试错 | 复杂几何空间推理易漂移，长串联调用易出现截断或如 `t12` 的参数振荡；纯文本模型缺少视觉反馈 | **可用性高，但绝不能替代确定性校验**：必须由本地几何引擎与 Stage Gate 兜底才能可靠交付 |
| **Codex（开发期编码代理）** | 承担 Part II → C2.121 的核心功能开发、工作台前端、3,700+ 自动化测试及多轮实测迭代 | 端到端工程实现速度极快，能同步补齐单测、脚本与文档 | 高频迭代中易产生“按案例堆补丁模块”的结构膨胀；自动编写的测试容易遗漏真实物理语义（如只测步道中心线忽略路宽） | **极强的实现加速器，但架构边界与测试有效性必须由人类团队把关** |
| **Antigravity / Gemini（架构精化与 C2.122 冲刺）** | 负责答辩反馈根因分析、`/grill-me` 决策收敛、C2.122 容错状态机与双下游导出实装、故障注入 PoC、便携打包排障及 Assignment 3 最终交付整合 | 擅长系统级权衡分析、跨模块快速原型与性能定位（如将体素导出由 >30s 优化至 1.6s） | 首次接入陌生内部模块时易对内部函数签名产生假设（如 `material()`/`basic()` 入参），需靠即时运行测试拦截 | **高价值的架构搭档与精化工具**：配合确定性验证脚本与交接文档后，产出可靠且可与 Codex 无缝接力 |

---

## 9. Team Member Contributions / 团队成员分工与贡献

> **Team 20（System Analysis and Design）**：共 3 名成员。以下分工依据仓库 Git 历史、课堂答辩演示包及 Part III 实际工作整理，供最终核对确认。

| 成员（学号） | GitHub 账号 | 在设计、开发、评估与交付中的核心贡献 | 代表性成果与分支 |
|---|---|---|---|
| **张昊** (`2452770`) | `misaka15135` / `张昊` | **总体架构设计与核心系统主程**：主导 WIR-C2 数据模型、MAS 调度与多层室内/校园/城建生成器、HTTP v2 局域网工作室架构、自动化测试体系、书店 Unity 6000.3.24f1 实机导入及 Team 20 课堂答辩交互演示包制作 | `simplification4class` 主线迭代（C2.21 → C2.121）、`WorldBuilder-Team20-Presentation`、Unity 实机与校园/室内实测 |
| **冉晋臣** (`2452775`) | `Rejoice-11` | **规划修复、在线模型实测与质量验证**：主导 DeepSeek 在线实测评估（`codex/deepseek-live-eval`）及 C2.21 空间规划、局部断点恢复与清单复核修复（`simplification4class-fixes` / PR #1），负责多题材场景对比测试与设计评审 | `codex/deepseek-live-eval`、PR #1 (`simplification4class-fixes`)、多题材生成评估与复测记录 |
| **宋博文** (`2453953`) | `SupexVoid` | **渲染创新拓展与答辩后 C2.122 架构精化交付**：探索真实 GIS 校园生成与 PBR/物理天空/动态水面渲染分支；针对课堂答辩老师反馈牵头落地 C2.122 防误差级联容错状态机、Unity 语义装配包与 Minecraft `.schem` 双真实下游导出、离线故障注入与导出 PoC 评估、Windows 便携版打包冒烟及 Assignment 3 最终报告整合 | `feat/gis-multitarget-innovation`、PR #2 (`feat/c2-122-resilience-downstream`)、`WorldBuilder-C2.122-win64.zip`、Assignment 3 最终提交包 |
