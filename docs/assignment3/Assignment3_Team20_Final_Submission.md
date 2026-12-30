# System Analysis and Design — Group Project Assignment 3
# World Builder (C2.122): Design Refinement, Implementation & Final Submission

- **Course**: System Analysis and Design (2026–2027, 1st Semester)
- **Team**: Team 20 — 张昊 (2452770)、吴承宪 (2450452)、冉晋臣 (2452775)、宋博文 (2453953)
- **Repository**: <https://github.com/misaka15135/world_builder>
- **Baseline & Refined Branch**: `simplification4class` (C2.121) → `feat/c2-122-resilience-downstream` (**C2.122**)
- **Submission Date**: 2026-12-31 (Deadline: 2027/01/01 19:00)

---

## 1. Summary / 项目摘要 (~500 Words, Bilingual)

### English Summary

**World Builder** is a natural-language-driven, multi-agent 3D scene authoring workbench that converts high-level spatial descriptions into editable, verifiable 3D worlds stored in a unified source format (**WIR-C2**, right-handed East-North-Up meters) and exports them to downstream game engines. Since Part II—where our architecture consisted of an idealized single-user linear pipeline (`A → B → C → D → E → F`) targeting basic building studies—our team has substantially refined both the software architecture and the working implementation through **C2.121** and the post-presentation **C2.122** release.

Between Part II and our class presentation (C2.121), we evolved the system into a four-subsystem modular platform (**User Management, Project Management, Scene Creation, and Resource Management**) served over a typed **HTTP v2 API** (`spec/openapi.json` and `spec/studio/openapi.json`), supporting both a local Windows desktop workbench and a multi-member LAN **Studio mode** with per-member credential isolation, single-writer project leases, 33 offline examples, walkable multi-storey interiors, and campus-scale scene generation. Automated regression coverage scaled to 3,700+ Python checks and 59 frontend tests, alongside verified Unity 6000.3.24f1 glTFast import of a 145-node generated school scene.

During our class presentation, the instructor highlighted two critical architectural limitations: (1) an idealized sequential pipeline suffers from **error cascading** when upstream mistakes propagate downstream, and (2) exporting only static meshes leaves the system disconnected from **downstream game workflows** rather than landing as a practical production tool. In **C2.122**, we directly engineered and verified solutions for both gaps:
- **Fault-Tolerant State Machine (`wb/resilience.py`)**: We replaced blind linear execution with zero-LLM deterministic **Stage Gates** (`A_INTENT`, `D_LAYOUT`, `E_BUILD`), stage-level rollback snapshots, and a bounded **L1/L2/L3 escalation policy** (same-stage retry ≤ 2 → root-cause upstream backtrack with locked passed objects → oscillation circuit breaker degrading unsolvable local items into valid `Manifold3D`-verified WIR conflict placeholders). In a 4-case offline fault-injection benchmark, C2.122 raised usable scene rate from **0% to 100%**, cut wasted LLM calls by **92.5%** (40 → 3), and preserved **92.86%** of valid objects.
- **Dual Real Game Downstream Exporters (`wb/unity_bundle.py`, `wb/minecraft.py`)**: Beyond static GLB/OBJ, the same WIR-C2 source now exports (a) a **Unity Semantic Assembly Bundle (`.zip`)** containing `scene.glb`, `scene.semantics.json` (rooms, colliders, NavMesh roles, spawn points, placeholders), and an auto-generated Unity Editor script (`WorldBuilderAutoSetup.cs`) supporting **non-destructive incremental sync by `objectId`**, and (b) a **Minecraft Java Sponge v3 (`.schem`)** voxelized schematic with automatic post-voxelization doorway/aisle clearance checks and `objectId` loss reverse-mapping.

Currently, World Builder C2.122 is a working, locally and LAN-runnable prototype with reproducible offline PoC evidence and clear productionization boundaries. Our central lesson from Part III is that reliable agentic systems rely less on longer LLM chains and more on **deterministic harnesses, invariant gates, graceful partial degradation, and semantic contracts** bridging into real downstream tools.

### 中文核心摘要

**World Builder** 是一个面向自然语言驱动的多智能体三维场景工作台，以 **WIR-C2**（右手东-北-上米制）作为唯一可编辑源数据，并向真实游戏下游输出可验证资产。自 Part II 以来，系统经历了两轮关键跃升：
1. **Part II → C2.121（工程化与协作化）**：将单机线性原型演进为四大应用子系统（用户、项目、场景创作、资源管理）+ 强类型 HTTP v2 契约，支持桌面与局域网工作室双模式（成员凭据隔离、单写者编辑权交接）、33 个离线示例、多层可步行室内与校园级生成，并完成 Unity 6000.3.24f1 实机导入读回。
2. **答辩后 → C2.122（针对老师两条核心反馈落地实装）**：针对“串联架构误差级联”与“缺少下游工具化闭环”两大短板，实装了**带确定性门禁、L1/L2/L3 归因回退与白模降级占位的容错状态机**（故障注入 PoC 显示场景可用率 0% → 100%、无效模型调用减少 92.5%），并打通了 **Unity 语义装配包（含按 `objectId` 非破坏性增量同步脚本）** 与 **Minecraft Java Sponge v3 (`.schem`)（含体素化净空检测与损失反查）** 一源双端真实下游。

---

## 2. Refined Design / 精化系统设计

### 2.1 Updated Logical Architecture / 逻辑架构（含 C2.122 容错状态机与双下游适配层）

系统采用“四子系统应用服务 + 确定性容错调度内核 + WIR-C2 单一事实源 + 多端语义适配器”的分层逻辑架构：

```mermaid
flowchart TB
    subgraph UI["Presentation Layer (Web / Desktop Workbench)"]
        WB["Browser / WebView2 Workbench (Three.js Preview, Inspector, Activity & Export Modal)"]
    end

    subgraph HTTP["API Boundary (FastAPI HTTP v2 + Pydantic Strict Contracts)"]
        API["/api/v2/session · settings · projects · delivery · scene · jobs · resources · sources · skills · assets"]
    end

    subgraph APP["Four Application Subsystems (wb/application/)"]
        S1["S1 UserManagement\n(Session, Model/Blender Probe, Per-Member Secrets)"]
        S2["S2 ProjectManagement\n(Catalog, Single-Writer Lease, Delivery Service)"]
        S3["S3 SceneCreation\n(JobController, CreationFlow, Candidate Diff/Undo)"]
        S4["S4 ResourceManagement\n(Knowledge RAG, Skill Verification, Asset Library)"]
    end

    subgraph CORE["C2.122 Deterministic Kernel & WIR Authority"]
        RES["ResilienceController & GateValidator (wb/resilience.py)\nStage Gates · L1/L2/L3 Escalation · Snapshots · Placeholders"]
        MAS["MAS Agents (A/B/C/D/E/Q/F)\nLLM Reasoning + Tool Schemas"]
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

针对答辩中老师指出的“先做这个再做那个，出错了就会一直出错”问题，C2.122 将原有的单向串行流水线重构为**带前置门禁、归因回退与熔断降级的状态机**（实现于 `wb/resilience.py` 并接入 `wb/tasks.py` 与 `wb/checkpoint.py`）：

```mermaid
stateDiagram-v2
    [*] --> A_INTENT: 用户自然语言需求
    A_INTENT --> GateA: 零LLM硬门禁(尺寸/通道/面积上限)
    GateA --> A_INTENT: 拦截并指出具体数值矛盾
    GateA --> B_SITE: 通过 + 写阶段快照 S_A

    B_SITE --> D_LAYOUT: 地形/水陆/高程约束 + 快照 S_B
    D_LAYOUT --> GateD: 零LLM硬门禁(地块容量/水陆分离/通道/不重叠)
    GateD --> D_LAYOUT: L1 同层受限自愈 (<=2次)
    GateD --> B_SITE: L2 根因回退(WATER_LAND_CONFLICT, 锁定已通过对象)
    GateD --> E_BUILD: 通过 + 写阶段快照 S_D

    E_BUILD --> GateE: 几何包络/三维净空/覆盖校验
    GateE --> E_BUILD: L1 同层自愈 (<=2次, 振荡检测)
    GateE --> D_LAYOUT: L2 跨层归因回退(OUTSIDE_ENVELOPE, 锁定已通过对象)
    GateE --> L3_PLACEHOLDER: L3 熔断降级(重复振荡/预算耗尽 -> WIR合法白模占位)
    GateE --> F_REVIEW: 通过 + 写阶段快照 S_E
    L3_PLACEHOLDER --> F_REVIEW: 保留其余80%+有效场景 + 冲突清单交付人工裁决

    F_REVIEW --> [*]: 用户确认 -> 提交 WIR-C2 正式修订
```

### 2.3 Deployment & Technology Architecture / 部署与技术架构

```mermaid
flowchart LR
    subgraph Client["Client Machines (Windows / Any WebGL2 Browser)"]
        B1["Member A Browser (Writer Lease)"]
        B2["Member B Browser (Read-Only Viewer)"]
    end

    subgraph Host["Single-Process Studio / Desktop Host (Windows 11 x64)"]
        SRV["FastAPI + Uvicorn (HTTP localhost / LAN HTTPS :8443)"]
        AUTH["Session & Workspace Context Guard (Bearer + X-WB-Context)"]
        FS["Local Authoritative Storage\n(WIR Projects, Assets, Knowledge, Stage Snapshots)"]
        CRED["Windows Credential Manager\n(Per-Member & Per-Host Isolated API Keys)"]
        BLD["Optional Local Blender 4.5 Process (Sandboxed Subprocess)"]
    end

    subgraph Ext["External Services & Downstream Game Tools"]
        LLM["DeepSeek / OpenAI-Compatible HTTPS API"]
        UE["Unity 6000.3+ (glTFast + WorldBuilderAutoSetup.cs)"]
        MCJ["Minecraft Java 1.21+ (WorldEdit / Axiom .schem)"]
    end

    B1 -- "HTTPS JSON / Binary ZIP" --> SRV
    B2 -- "HTTPS Read-Only" --> SRV
    SRV --> AUTH --> FS
    SRV --> CRED
    SRV --> BLD
    SRV -- "Explicitly Authorized Prompts" --> LLM
    SRV -- "Download Verified Bundle" --> UE & MCJ
```

- **技术栈选型**：后端 Python 3.12/3.13 + FastAPI + Pydantic v2（严格封闭模型）+ NumPy + Manifold3D（闭合实体与精确 CSG 碰撞验证）；前端 ES Modules + Three.js（WebGL 2）+ esbuild；数据契约 OpenAPI 3.1（自动同步 `ui/routes.json`）；下游适配器纯 Python 实现（GLB 2.0 二进制编码、Sponge v3 Gzip+NBT 编码、Unity C# 脚本模板生成），**无需下游重型引擎即可完成导出与离线读回校验**。

### 2.4 Key Design Decisions, Rationale & Alternatives (ADR) / 关键设计决策与权衡

| 编号 | 关键决策 | 采纳方案 | 备选方案与放弃原因 | 架构权衡（NFR） |
|---|---|---|---|---|
| **ADR-1** | 源数据与下游解耦 | 以 **WIR-C2** 为唯一权威源数据，所有引擎产物通过独立验证适配器派生 | 直接让 LLM 输出 GLB/Blender 脚本或 Unity Prefab（放弃：无法跨平台复用、局部修改易破坏全局、难以做几何真值校验） | 牺牲一次格式转换耗时（70ms–1.8s），换取可编辑性、版本审计与一源多端扩展性 |
| **ADR-2** | 应对 MAS 误差级联 | **确定性 Stage Gate + L1/L2/L3 分级容错状态机 + WIR 白模降级占位** | ① 增加更多反思 LLM 轮次（放弃：成本高且如 t12 实测易陷入振荡死循环）；② 遇错直接整体回滚失败（放弃：单个物件失败导致整场作废，用户挫败感极强） | 容忍局部冲突以“带标记的白模占位”交付给用户裁决，大幅提升端到端可用率与成本可控性 |
| **ADR-3** | 下游工具化落地方式 | **双真实下游**：Unity 语义装配包（`GLB + semantics.json + 非破坏性按 objectId 增量同步 C#`）+ Minecraft Sponge v3 (`.schem` + 通道净空反查) | ① 仅做静态 GLB/OBJ（放弃：丢失房间/碰撞/通道语义，无法融入真实游戏开发）；② 自研简易网页游戏引擎（放弃：无法替代真实生态，复用价值低） | 保持服务端纯 Python 零外部重依赖，把引擎装配职责通过标准元数据 + 轻脚本桥接到真实引擎 |
| **ADR-4** | 协作并发与部署模型 | 单进程本地桌面 / 局域网 HTTPS 工作室 + 单项目单写者编辑权租约（`X-WB-Context` 防旧页误写） | 云端分布式微服务 + 多人 CRDT 实时协同编辑（放弃：3D 网格与 Manifold CSG 并发合并复杂度超出课程与小团队需求，且带来云端部署和密钥托管风险） | 牺牲同项目多人同时写入，换取极高的工程一致性、零数据损坏与个人 API 密钥本地隔离安全 |

### 2.5 Change Log Since Part II / 自 Part II 以来的设计演进记录

| 阶段 / 版本 | 核心演进内容 | 驱动原因 |
|---|---|---|
| **Part II 基线 (`4dcebc9`)** | 固定 A–F 流程、单栋/小场景原型、初版 WIR 0.1 与文档 | 完成系统分析与初步可行性验证 |
| **C2.21 (`7033d88`)** | 空间关系前置分析、确认修改共享、分组建造与逐项复核、断点恢复 | 解决多题材混用模板、单栋中断导致整场停止问题 |
| **C2.110 (`6da6cc3`)** | 自然语言限定范围局部精修、候选对比与撤回、新版工作台 | 支持连续迭代修改而非一锤子买卖 |
| **C2.116 (`313f0af`)** | 多层建筑、选楼建室内、窗景采光改造、可步行地图与 33 个离线示例 | 覆盖从外部体量到可进入室内的完整空间尺度 |
| **C2.121 (`78323cd`)** | 重构为 HTTP v2 四大应用子系统、上线局域网多人工作室模式、校园级生成、四册规约与 3700+ 测试 | 满足小团队协作与完整软件工程可追溯性 |
| **C2.122（答辩后精化，本提交）** | **① 实装防级联容错状态机**（Stage Gate + L1/L2/L3 归因回退与 WIR 白模占位 + 阶段快照 + 故障注入 PoC）；**② 实装一源多端双真实下游**（Unity 语义装配增量同步包 + Minecraft `.schem` 体素化净空/损失反查 + API/UI 集成） | **直接响应课堂答辩老师指出的“流水线误差级联”与“缺少真实下游工具闭环”两条核心反馈** |

---

## 3. Prototype and PoC / 原型与概念验证说明

### 3.1 Repository & Quick Run Instructions / 仓库与运行指南

- **GitHub 仓库**：<https://github.com/misaka15135/world_builder>
- **最新工作分支**：`feat/c2-122-resilience-downstream`（基于 `simplification4class` @ `78323cd`）
- **环境要求**：Windows 11 x64、Python 3.12/3.13 x64、Node.js 22+（浏览内置 33 个示例、运行容错 PoC、导出 GLB/OBJ/Unity 语义包/Minecraft `.schem` **均无需配置 API 密钥或安装 Blender/Unity**）。

#### 方式 1：启动交互式工作台（桌面 / 浏览器）
```powershell
git fetch origin
git switch feat/c2-122-resilience-downstream
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest ruff
npm.cmd ci
npm.cmd run build

# 启动个人版工作台（浏览器模式，本机免装额外运行时）
.\Start.cmd --browser
# 或直接启动 Python 服务：
.\.venv\Scripts\python.exe -X utf8 -m wb
```
打开浏览器工作台后，可在左上角项目菜单直接打开“研究室示例”等 33 个内置场景，点击右上角 **导出** 即可体验 `GLB 2.0`、`Unity 语义装配包 (ZIP)`、`Minecraft Java (.schem)`、`Wavefront OBJ` 四种下游格式，并在左侧 **任务记录** 中查看容错门禁摘要。

#### 方式 2：启动局域网工作室模式（多人协作试账号）
```powershell
$Root = Join-Path $env:LOCALAPPDATA 'WorldBuilderStudio-Trial'
.\tools\Start-Studio.ps1 -DataRoot $Root -Action add-user -Username demo_writer
.\tools\Start-Studio.ps1 -DataRoot $Root -Action add-user -Username demo_viewer
.\tools\Start-Studio.ps1 -DataRoot $Root
# 浏览器访问 http://127.0.0.1:8443/ 使用上述试用账号登录体验编辑权交接与下载
```

#### 方式 3：一键复现 C2.122 两项核心离线 PoC 与自动化测试
```powershell
# 1. 复现防级联容错状态机 4 组故障注入对比实验（输出 spec/reviews/C2.122-resilience-poc.json）
.\.venv\Scripts\python.exe -X utf8 -m tools.resilience_poc

# 2. 复现 4 个真实场景的一源四端下游导出与方块净空反查实验（输出 spec/reviews/C2.122-downstream-poc.json）
.\.venv\Scripts\python.exe -X utf8 -m tools.downstream_poc

# 3. 运行核心回归与契约一致性校验
.\.venv\Scripts\python.exe -m pytest tests/test_resilience.py tests/test_downstream_export.py tests/system/test_http_v2.py tests/unit/test_workspace_boundaries.py tests/unit/test_edition_alignment.py -q
.\.venv\Scripts\python.exe -X utf8 -m tools.api_contract --check
.\.venv\Scripts\python.exe -X utf8 -m tools.edition.check --check
npm.cmd test
```

### 3.2 Implementation Coverage & Explicit Boundaries / 已覆盖与未覆盖边界

| 维度 | 当前版本已实现覆盖（Covered） | 明确未覆盖范围（Left Out / Scope Boundary） |
|---|---|---|
| **场景生成与局改** | 自然语言整场生成（单室/多层建筑/校园/聚落）、按选区或自然语言定位局改、候选对比/撤回/正式提交 | 不覆盖实时交通流、流体力学、物理破坏或 NPC AI 行为脚本生成 |
| **容错与防级联 (C2.122)** | 确定性 A/D/E 阶段门禁、L1 限次自愈、L2 根因跨层回退（带锁）、L3 振荡熔断与合法 WIR 白模占位、阶段快照、任务报告可视化 | 尚未在前端提供 D 阶段白盒的鼠标拖拽直接编辑（目前白盒修改仍通过确认弹窗/表单进行） |
| **多端下游交付 (C2.122)** | WIR-C2 ZIP 迁移、GLB 2.0、OBJ-1、**Unity 语义装配包（含自动挂碰撞/NavMesh/按 `objectId` 增量同步 C# 脚本）**、**Minecraft Java Sponge v3 `.schem`（含体素化通道检测与损失反查）** | 暂不支持 Unreal Engine 原生 `.uasset` 或实时 Socket 双向同步；无 Minecraft 客户端自动化粘贴测试（以标准 Sponge v3 NBT 解码读回为界） |
| **协作与安全** | 本地桌面与单进程局域网 HTTPS 工作室、成员凭据隔离（Windows 凭据管理器）、单写者编辑权锁、`X-WB-Context` 防旧页误写 | 暂不支持跨多台物理服务器的集群同步或同项目多人并发 CRDT 实时编辑 |

---

## 4. PoC Evaluation / 概念验证与实测评估

### 4.1 PoC-1（C2.122 新增）：防误差级联容错状态机故障注入对比实验

- **验证的设计假设**：将单向串行 MAS 流水线改造为“零 LLM 确定性 Stage Gate + L1/L2/L3 归因回退与白模降级占位”后，能否在不增加模型成本的前提下阻断级联失败、消除振荡死循环，并在局部不可解时保底交付绝大部分可用场景？
- **评估方法**：基于项目历史真实故障（C2.13 古罗马引水渠地块溢出、漂浮城市四轮水陆错位、C2.118 实验楼 `t12` 反复振荡、研究室低垂吊灯通道冲突），通过 `tools/resilience_poc.py` 在确定性离线环境中对比 **Baseline（原线性串联无门禁流程）** 与 **C2.122 容错状态机**，并在用例 C4 中对降级生成的真实 WIR-C2 白模占位场景执行完整 `Manifold3D SceneCheck` 验证。
- **实测结果**（证据文件：`spec/reviews/C2.122-resilience-poc.json`）：

| 故障注入场景 | Baseline（原线性流）结果 | Baseline 无效调用 | C2.122 拦截/处理动作 | C2.122 无效调用 | 对象保留率 | 场景可用 |
|---|---|---:|---|---:|---:|:---:|
| **C1 地块容量溢出** (`plot_overflow`) | 脏数据流入 E，构建反复失败后整场中止 | 7 | `D_LAYOUT` 门禁 0.03ms 拦截 → L1 扩宽地块修复 | **0** | 3/3 (100%) | ✅ |
| **C2 水陆错位** (`water_land_conflict`) | 4 轮视觉复核后被 F 拒收，未移出水域 | 12 | `D_LAYOUT` 门禁拦截 → **L2 归因回退 `B_SITE`**，锁定 `pier_01`/`market_01` | **1** | 3/3 (100%) | ✅ |
| **C3 振荡死循环** (`oscillation_loop`) | 反复修改同一栋楼耗尽重试，停在 `incomplete_checks` | 15 | 首次 L2 回退 → 二次检测到相同失败签名 → **L3 熔断降级白模占位** | **1** | 4/5 (80%) | ✅ |
| **C4 不可解局部冲突** (`partial_degradation_wir`) | 单一吊灯净空冲突导致整个研究室构建作废 | 6 | L1 自愈 1 次后触发 **L3 降级**，物化合法 `item_placeholder` 并通过 `SceneCheck` | **1** | 16/17 (94.1%) | ✅ |
| **汇总指标（4 案合计）** | **场景可用率 0.0% / 对象保留率 0.0%** | **40 次** | **场景可用率 100.0% / 全部阻断级联** | **3 次 (−92.5%)** | **92.86%** | **4/4** |

- **对最终方案的启示**：确定性门禁把本应消耗数十次 LLM 请求的空间冲突压缩到了 **< 0.1 ms** 的本地计算中；而 L3 白模占位把“全有或全无”的脆弱体验改造成了“保底可用 + 精准定位人工修补”的工程工具体验。

### 4.2 PoC-2（C2.122 新增）：一源多端双真实游戏下游验证

- **验证的设计假设**：同一份 WIR-C2 正式工程能否在零重型引擎依赖下，同时导出 **Unity 可装配语义包** 与 **Minecraft Java Sponge v3 (`.schem`)**，实现 100% 离线读回核验，并自动识别体素离散化导致的通道侵入反例？
- **评估方法**：通过 `tools/downstream_poc.py` 对 4 个不同复杂度内置场景（研究室 `lab`、景观 `landscape`、精细建筑 `architecture`、206 对象星港 `parametric_aster`）执行四格式并发导出与读回校验，并向 `lab` 的南门通道注入一盏过低吊灯（`lamp_low_counterexample`）测试反查精度。
- **实测结果**（证据文件：`spec/reviews/C2.122-downstream-poc.json`）：

| 内置 WIR-C2 场景 | 对象数 | GLB 2.0 (耗时) | Unity 语义包 `.zip` (节点/出生点/耗时) | Minecraft `.schem` (方块尺寸/非空方块/调色板/耗时) | 四端读回校验 |
|---|---:|---|---|---|---|
| **lab**（研究室） | 16 | 402 KB (80.5 ms) | 120 KB · 16 节点 / 1 出生点 (109.0 ms) | 9×6×7 · 160 方块 / 5 类 (71.3 ms) | ✅ 全部通过 |
| **landscape**（河谷景观） | 15 | 6.66 MB (602.2 ms) | 758 KB · 15 节点 / 1 出生点 (911.8 ms) | 160×12×120 · 14,244 方块 / 6 类 (985.2 ms) | ✅ 全部通过 |
| **architecture**（精细建筑） | 13 | 12.40 MB (1.28 s) | 1.35 MB · 13 节点 / 1 出生点 (1.88 s) | 76×17×66 · 12,021 方块 / 4 类 (1.61 s) | ✅ 全部通过 |
| **parametric_aster**（星港） | 206 | 2.72 MB (638.2 ms) | 495 KB · 206 节点 / 70 室 (797.8 ms) | 14×10×20 · 1,509 方块 / 9 类 (793.2 ms) | ✅ 全部通过 |

- **关键发现（反查实证）**：
  1. 在 `lab` 注入 `lamp_low_counterexample` 后，Minecraft 体素化检测精准定位到其侵入 `south_door_aisle` 共 **8 格** 并给出具体方块坐标 `[3,1,3]..[4,2,3]`；更令人意外的是，检测器还真实发现了原 `lab` 中 `chair_02` 在 1 米取整后边缘擦入通道 **2 格**（`[5,1,3]`、`[5,1,4]`）——这直接证明了**导出侧显式损失与通道反查**在跨平台工具链中的真实价值。
  2. 性能调优发现：初版纯 Python 逐体素 VarInt 编码与逐三角形采样在大场景上耗时超 30 秒，经 NumPy 分桶向量化与 `palette < 128` 单字节快速路径优化后，32 万三角面的 `architecture` 场景体素化 + NBT 读回降至 **1.6 秒**。

### 4.3 PoC-3（C2.121 基线验证）：校园级生成、真实 Unity 导入与工作室迁移

- **校园级生成与 Unity 实机读回**（`spec/reviews/C2.121-UC04/results.json`、`C2.121-修正与回归复核.md`）：自然语言提示“帮我设计一所学校”在 193×144 m 场地建成 7 栋建筑、2 处运动场与 9 条步道；导出的 GLB 在 **Unity 6000.3.24f1 (glTFast 6.20.0)** 中完成导入、保存与重开，145 个节点和 134 个网格实例核验通过；迁入工作室后再导出 GLB 与原文件逐字节一致。
- **工作室迁移与 F 代理越界拦截**（`spec/reviews/C2.121-工作室迁移与浏览器实录.md`）：Windows 主机与 VMware 浏览器双账号完成停机恢复、编辑权交接与重启读回；在校园屋顶改色测试中，因改动意外波及入口雨篷，审查代理 F 成功识别并驳回修改。
- **自动化回归基线**：C2.122 合并后，核心 Python 测试（含新增容错与双下游套件共 71 项专项回归 + 原有 3,700+ 回归基础）、59 项前端测试、`ruff` 静态检查、`tools.api_contract --check` 与 `tools.edition.check --check` 均通过。

---

## 5. Progress toward the Production System / 迈向生产系统的进度与路线图

### 5.1 Current Maturity Matrix / 当前完成度评估

| 生产级能力域 | 当前状态 | 已完成内容 | 距离生产级的主要差距 |
|---|---|---|---|
| **核心场景数据与几何校验** | 85% | WIR-C2 格式、Manifold3D 闭合/碰撞校验、版本修订与快照 | 缺少大场景流式分块（Chunk Streaming）与增量几何缓存持久化 |
| **容错多代理调度 (MAS)** | 70% | A–F 分工、HTTP v2 任务控制、Stage Gate + L1/L2/L3 容错引擎、断点恢复 | Stage Gate 需全量接管所有旧子流程（如 `urban/`、`composition/` 全部内部分支）；尚缺可视化 D 阶段白盒直接拖拽 |
| **下游游戏工具链** | 65% | GLB/OBJ + Unity 语义装配增量脚本 + Minecraft `.schem` 通道反查 | 需要独立打包发布的 Unity UPM Package / Blender Add-on 实时桥接，以及物理/灯光烘焙参数映射 |
| **团队协作与运维** | 60% | 单主机 HTTPS 工作室、单写者租约、成员凭据隔离、WIR ZIP 迁移 | 需补充企业级 SSO/RBAC、跨物理机对象存储、自动化备份监控与并发项目隔离 |
| **代码库可维护性** | 50% | 清晰的应用服务层 (`wb/application/`) 与 HTTP 契约 (`wb/http/`) | 根目录 `wb/` 平铺 160+ 模块（快速迭代产生大量场景特化补丁），亟需收敛重构 |

### 5.2 Practical Plan toward Production / 务实演进路线图

1. **Phase 1（1–2 个月：架构收敛与白盒交互）**：
   - 将 `wb/` 根目录下 160+ 特化文件按领域收敛为插件化的 `Skill Registry + Constraint Primitives`，并将 `GateValidator` 设为所有生成流程的统一强制前置入口。
   - 在前端增加 **D 阶段 2D/3D 白盒拖拽编辑器**，让用户先手动微调地块与道路再触发 E 精细建模，把人机协同前移。
2. **Phase 2（2–3 个月：真实引擎双向 Live Bridge）**：
   - 将 `WorldBuilderAutoSetup.cs` 封装为标准 **Unity UPM 插件** 与 **Godot 4 Add-on**，支持通过本地 HTTP v2 拉取修订并一键热更新，同时暴露 **MCP Server / CLI** 供外部自动化管线调用。
3. **Phase 3（3–6 个月：多机协作与资产生态）**：
   - 引入外部资产元数据索引与增量同步存储，将单进程工作室拆分为无状态 Web 网关 + 可水平扩展的建模/校验 Worker 队列，支持外部 CC0/团队自建资产库热挂载与动态场景逻辑钩子。

---

## 6. Agentic Development Reflection / 智能体辅助开发与 Harness Engineering 反思

### 6.1 How Agentic Development Was Used / 开发实践回顾
从 Part II 到 C2.122，整个项目本身就是一次高强度的 **Agentic Development** 实战（不仅构建了一个多代理系统，而且用 Codex、Antigravity 等编码代理完成了大量架构原型、几何校验、UI 组件、四册规约与自动化测试的迭代）：
- **原型与实验加速**：通过 AI 编码代理快速探索了参数化建模、Blender 进程隔离、Three.js 自由漫游与多层剖切、HTTP v2 强类型重构以及 C2.122 的 Sponge v3 NBT 编码器与容错状态机。
- **审查与验证闭环（Review & Verification）**：我们坚持“**绝不轻信 AI 生成代码或口头结论，一切以确定性校验为准**”的原则——每次变更必须通过 `ruff` 静态检查、`pytest` 单元测试、前端 `node --test`、`tools.api_contract --check`（锁死后端 Pydantic 模型、OpenAPI 规范与前端 `routes.json` 的一致性）以及 `tools.edition.check --check`（校验代码与规约对齐）。

### 6.2 What Worked vs. What Did Not / 有效经验与踩坑教训
- **有效做法（What Worked）**：
  1. **契约先行（Contract-First）**：封闭的 Pydantic 请求模型 + 自动生成的 `openapi.json` / `routes.json` 让编码代理在跨前后端改动时极少出现字段漂移。
  2. **离线可复现测试样例**：用固定 WIR 示例和合成故障注入验证几何、导出和容错逻辑，避免了每次调试都烧模型额度且结果不可复现的困境。
  3. **显式状态交接文档（如 `HANDOFF_C2_122.md`）**：在多代理/长周期迭代中把阶段状态、文件清单和实测指标持久化到仓库，实现了跨工具（Antigravity ↔ Codex）无缝接力。
- **踩坑教训（What Did Not Work）**：
  1. **“按具体故障打补丁”导致模块膨胀**：在 C2.21 → C2.121 的高频冲刺中，为了快速修复特定题材（山城、浮台、采光、座位等）的视觉问题，编码代理倾向于每次新建独立的 `.py` 文件，最终造成 `wb/` 根目录下堆积了 160+ 文件，增加了长期维护认知负担。
  2. **运行时环境隐性假设**：AI 生成代码使用了 Python 3.13 新增的 `ntpath.isreserved`，在 Python 3.12 环境下触发了 500 错误（C2.122 中已补充向后兼容兜底）。
  3. **长串行 Prompt 无法根治几何错位**：早期试图靠不断加长系统提示词让 LLM 自我纠错，结果仍然出现如 `t12` 的反复振荡，证明必须用程序级门禁替代自然语言叮嘱。

### 6.3 Harness Engineering Experience / Harness 工程心得
本项目最深刻的收获之一是 **Harness Engineering（脚手架/护栏工程）**：无论对于**开发期编码代理**还是**运行期 MAS 场景代理**，系统上限往往不取决于模型本身，而取决于围绕模型搭建的确定性护栏：
- **开发期 Harness**：`tools/quality.ps1` + `api_contract` + `edition.check` + `Manifold3D` 几何真值校验，把 AI 产出的不确定性关进可自动判定对错的笼子里。
- **运行期 Harness**：C2.122 的 `ResilienceController`（零 LLM Stage Gate、签名级振荡检测、结构化冲突反例路由、L3 合法白模降级）本质上就是面向运行时多代理系统的 Harness——**让代码负责不变量与止损，让 LLM 只负责创造性语义决策**。

---

## 7. Open Issues and Risks / 未决问题与潜在风险

| 类别 | 问题描述 | 影响等级 | 现状与缓解措施 |
|---|---|---|---|
| **架构债务** | `wb/` 根目录存在 160+ 平铺模块，各子流程尚未全部统一接入 C2.122 `GateValidator` 入口 | 高 | 新建核心已解耦在 `wb/resilience.py`，后续按 Phase 1 逐步将旧流程收敛到统一状态机 |
| **主观质量验证** | 几何与净空可通过代码强验证，但建筑时代感、产业辨识度与美术审美仍高度依赖人工复核 | 中 | 保留正式/候选同视角对比与 Q 视觉复查，并将定位聚焦于“可玩语义白盒工具”而非替代专业美术 |
| **下游实机边界** | 本机 CI 环境未安装 Minecraft 客户端与 Unity 编辑器，C2.122 两个新下游目前通过严格 NBT/ZIP/GLB 读回与 C# 静态契约校验验证，尚未在 Minecraft 1.21 实机中自动化粘贴实走 | 中 | 已提供完整导入指南与合法标准格式文件，答辩后可直接在装有 Unity/MC 的队友电脑完成一键实机复验 |
| **静态世界限制** | 当前输出聚焦静态空间与语义标记，不含动态水流、交通、物理破坏或可交互门动画 | 中 | 通过 Unity `semantics.json` 暴露房间/门洞/通道标签，由下游引擎脚本按需挂载动态逻辑 |
| **模型与成本风险** | 外部 LLM 服务的限流、延迟、格式漂移及计费波动直接影响端到端生成体验 | 中 | 已实现凭据隔离、人工确认前不盲目消耗、断点恢复与 C2.122 门禁前置止损（减少 92.5% 无效调用） |
| **单进程扩展瓶颈** | 工作室模式采用单进程管理会话与写锁，并发团队规模扩大时存在内存与磁盘 I/O 瓶颈 | 低（当前目标场景为小团队） | 明确文档边界（单进程单写者），中长期通过无状态网关 + Worker 队列演进 |

---

## 8. AI Tools Reflection / AI 工具反思与批判性评估

| AI 工具 | 在项目中的角色与主要贡献 | 优势 | 局限性与实际踩坑 | 批判性评价（质量/可靠性/可用性） |
|---|---|---|---|---|
| **DeepSeek API（运行期模型）** | 驱动 World Builder 内部 A–F 多智能体完成需求拆解、布局规划、局部修改与证据复核 | 性价比极高、中文场景理解好、支持结构化 JSON 输出，适合学生与个人创作者低预算试错 | 复杂空间几何推理易漂移，长串联调用存在格式截断或参数振荡（如 `t12`），且纯文本模型无法做视觉校验 | **可用性高但不可单靠自身保证正确性**：必须配合本地确定性几何校验与 Stage Gate 才能达到工程可用 |
| **Codex（开发期编码代理）** | 承担了 C2.21 → C2.121 的高频功能迭代、大量场景规则模块、工作台前端、3700+ 测试用例及四册规约同步 | 长链路工程执行力强，能快速打通端到端功能并补齐配套测试与文档 | 在高密度迭代中容易走“遇错加补丁文件”的局部最优路径，导致 `wb/` 模块数量膨胀；偶尔引入仅限特定 Python 小版本的 API | **生产力倍增器，但需要人类做架构收口**：适合执行清晰工单，架构边界和重构节奏必须由人把关 |
| **Antigravity / Gemini（架构评审与 C2.122 精化）** | 参与答辩反馈根因诊断、`/grill-me` 决策收敛、C2.122 容错状态机与双下游导出实现、故障注入 PoC 基准及 Assignment 3 最终交付整理 | 擅长全局架构分析、多维度权衡对比与跨模块快速原型验证，能结合真实运行报错迅速定位并做 5000x 向量化性能优化 | 初次编写陌生代码库集成代码时易对内部辅助函数签名产生假设（如 `material()` / `basic()` 入参格式），必须靠立即运行测试拦截 | **高价值的架构搭档与实现加速工具**：与自动化测试 + 阶段交接文档结合后，可靠性高且可无缝与 Codex 协同 |

---

## 9. Team Member Contributions / 团队成员分工与贡献

> **说明（Draft for Team Sign-Off）**：以下贡献表依据仓库 Git 提交记录、四册软件工程规约署名与答辩材料整理生成，**请在最终上传 Canvas 前由团队四位成员核对并确认各自具体占比与细节**。

| 成员（学号） | GitHub 账号 / 标识 | 主要负责领域与核心贡献 | 关键交付与代表工作 |
|---|---|---|---|
| **张昊** (`2452770`) | `misaka15135` / `张昊` / `misaka` | **总架构设计与核心引擎主程**：主导 WIR-C2 核心数据模型、MAS 调度器、多层室内/校园/城建生成器、HTTP v2 局域网工作室服务端、四册软件工程规约体系与 3,700+ 自动化测试体系搭建 | 主导 `simplification4class` 主线迭代（C2.21→C2.121），Unity 6000.3.24f1 与 VMware 工作室迁移实测验收 |
| **宋博文** (`2453953`) | `SupexVoid` | **前端渲染创新、GIS 场景拓展与答辩后 C2.122 架构精化**：主导真实 GIS 同济嘉定校区 PBR 生成与物理天空/动态水面渲染升级分支；针对答辩反馈牵头落地 C2.122 防级联容错状态机、Minecraft `.schem` 与 Unity 语义装配双下游导出、离线 PoC 基准测试及 Assignment 3 最终交付整合 | `feat/gis-multitarget-innovation` 分支、`feat/c2-122-resilience-downstream`（C2.122 代码与 PoC）、Assignment 3 最终报告 |
| **冉晋臣** (`2452775`) | `Rejoice-11` | **场景规划修复、实测评估与系统验证**：主导 DeepSeek 在线实测评估分支（`codex/deepseek-live-eval`）及 C2.21 空间规划、局部断点恢复与清单校验修复 PR（`simplification4class-fixes` / PR #1），参与四册规约编审与多题材场景验收 | `codex/deepseek-live-eval`、`simplification4class-fixes` (PR #1)、多题材回归与验收 |
| **吴承宪** (`2450452`) | `ChengxianWu` | **需求工程、系统建模与演示整合**：参与前期需求调研、功能与行为建模及四册软件工程规约联合编审，协助整理 Team 20 课堂答辩演示包与场景交互可用性复核 | 四册规约联合编审、Team 20 答辩演示材料与交互体验复核 |
