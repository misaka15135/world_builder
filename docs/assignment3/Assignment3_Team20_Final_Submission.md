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

**World Builder** is a natural-language-driven, multi-agent 3D scene authoring workbench that turns spatial descriptions into editable, geometrically checked 3D scenes stored in a shared source format (**WIR-C2**, right-handed East-North-Up meters) and exports them to game engines. Since **Part II (Assignment 2)**—when the design used a fixed single-user `A → B → C → D → E → F` pipeline (`4dcebc9`) tested on small style studies—Team 20 has refined both the architecture and the working prototype through our class presentation (**C2.121**) and our post-presentation release (**C2.122**).

Between Part II and our presentation (**C2.121**), we reorganized the backend into four application services (User Management, Project Management, Scene Creation, and Resource Management) behind a typed **HTTP v2 API** (`spec/openapi.json` and `spec/studio/openapi.json`). The system runs either as a local Windows desktop workbench or as a LAN/Tailscale-accessible **Studio mode** with per-member credential isolation and single-writer project leases. We verified the prototype on multi-turn bookstore edits imported into **Unity 6000.3.24f1 (glTFast 6.20.0)** (`16.000 × 8.773 × 14.000 m`), campus-scale planning (**青禾综合学校**, entry-first siting with 8 walkways), and two-storey library interior retrofits.

During Q&A, the instructor identified two architectural weaknesses: (1) a sequential agent pipeline lets upstream errors cascade downstream, and (2) exporting static meshes alone leaves the system disconnected from real downstream game workflows. In **C2.122**, we addressed both points directly in code:
- **Fault-Tolerant State Machine (`wb/resilience.py`)**: We added zero-LLM deterministic **Stage Gates** (`A_INTENT`, `D_LAYOUT`, `E_BUILD`), stage rollback snapshots, and a bounded **L1/L2/L3 escalation policy** (local retry up to 2 attempts, root-cause upstream backtrack with passed objects locked, and an oscillation circuit breaker that degrades unsolvable items into `Manifold3D`-valid WIR conflict placeholders). On a 4-case offline fault-injection benchmark modeled on our earlier failures (including the `t12` oscillation case), C2.122 increased usable scene rate from **0% to 100%**, reduced wasted LLM calls by **92.5%** (40 to 3), and preserved **92.86%** of valid objects.
- **Dual Game Downstream Exporters (`wb/unity_bundle.py`, `wb/minecraft.py`)**: From the same WIR-C2 source, the workbench now exports (a) a **Unity Semantic Assembly Bundle (`.zip`)** containing `scene.glb`, `scene.semantics.json` (rooms, colliders, NavMesh roles, spawn points, placeholders), and a generated Unity Editor script (`WorldBuilderAutoSetup.cs`) for non-destructive incremental sync by `objectId`, and (b) a **Minecraft Java Sponge v3 (`.schem`)** schematic with vectorized voxelization, post-voxelization doorway/aisle clearance checks, and `objectId` loss reverse-mapping.

World Builder C2.122 runs locally from source or via a `--smoke`-verified Windows portable package, supported by reproducible offline PoCs. Our main lesson from Part III is that reliable agentic software relies on deterministic checks, clear stage invariants, partial degradation, and semantic export contracts rather than longer LLM chains.

### 中文核心摘要

World Builder 是一个用自然语言驱动的多智能体三维场景工作台。系统以 WIR-C2（右手东-北-上，米制）作为统一的可编辑源文件，并向真实游戏平台导出可用场景。自 Part II（Assignment 2）的固定单机 A–F 线性原型（`4dcebc9`）以来，项目经历了两轮主要调整：

1. **Part II 到课堂答辩（C2.121）**：后端按职责拆成四个应用服务和强类型 HTTP v2 接口，支持本机桌面和 Tailscale 私有组网工作室两种用法（账号凭据按人隔离、同一项目只允许一人写入）。我们用这套版本完成了书店三轮连续修改及 Unity 6000.3.24f1 实机导入读回、青禾综合学校校园规划（先留入口、再排 8 条步道）和图书馆分层室内改造。
2. **答辩后修改到最终提交（C2.122）**：针对答辩时老师指出的两个问题——串联流程出错后会一路错下去、系统缺少明确的下游去向——我们在代码里补了两块内容：一是带确定性门禁、L1/L2/L3 归因回退和白模降级占位的容错状态机（4 组故障注入对照中，场景可用率从 0% 提到 100%，无效模型调用减少 92.5%）；二是同一份 WIR-C2 的双游戏下游导出，包括 Unity 语义装配包（附按 `objectId` 增量同步的 C# 脚本）和 Minecraft Java Sponge v3 (`.schem`)（附体素化通道净空检测与损失反查）。

---

## 2. Refined Design / 精化系统设计

### 2.1 Updated Logical Architecture / 逻辑架构（含 C2.122 容错状态机与双下游适配层）

系统按四层组织：浏览器工作台负责交互与预览，HTTP v2 接口负责参数校验与上下文检查，四个应用服务分别管理账号、项目、创作任务和资料资产，底层由容错调度内核、WIR-C2 源工程和多平台导出适配器共同维护数据一致性。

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

答辩时老师指出，按顺序“先做这个再做那个”，只要前一步出了偏差，后面就会跟着一直错。C2.122 在 `wb/resilience.py` 中把单向流程改成了带门禁、归因回退和熔断降级的状态机，并接入了 `wb/tasks.py` 和 `wb/checkpoint.py`：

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

部署方式沿用课堂展示的 Windows 单主机方案：成员用支持 WebGL2 的浏览器通过局域网或 Tailscale 私有网络访问主机，无需在每台客户端安装 Blender，也省去了单独租用云服务器的开销。项目文件、个人模型密钥和下游导出统一在主机侧管理。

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

- **技术栈与选型理由**：后端使用 Python 3.12/3.13、FastAPI、Pydantic v2（严格封闭请求模型）、NumPy 和 Manifold3D（闭合实体与碰撞检查）；前端使用 ES Modules、Three.js 和 esbuild；接口契约由 OpenAPI 3.1 生成并同步到前端 `ui/routes.json`。GLB 2.0、OBJ-1、Unity 语义包和 Minecraft Sponge v3 `.schem` 均由纯 Python 实现，服务端不依赖 Unity 或 Minecraft 客户端即可完成导出与离线读回校验。

### 2.4 Key Design Decisions, Rationale & Alternatives (ADR) / 关键设计决策与权衡

| 编号 | 关键决策 | 采纳方案 | 备选方案与放弃原因 | 架构权衡（NFR） |
|---|---|---|---|---|
| **ADR-1** | 源数据与平台解耦 | 以 WIR-C2 作为唯一源数据，所有目标格式通过独立适配器生成并读回核验 | 让 LLM 直接生成 GLB、Blender 脚本或 Unity Prefab（放弃：换平台就要重做，局部修改容易牵动全局，也难做统一几何校验） | 导出多花 70ms–1.8s 的转换时间，换取可重复编辑、修订追踪和跨平台扩展能力 |
| **ADR-2** | 应对 MAS 误差级联 | 确定性 Stage Gate + L1/L2/L3 分级容错状态机 + WIR 白模降级占位 | ① 增加更多 LLM 反思轮次（放弃：费用增加且如 `t12` 实测仍可能来回振荡）；② 单个物件失败就中断整场（放弃：已建好的大部分场景直接作废） | 允许无解的局部先用带冲突说明的合法白模占位，交给人决定如何修改，提高整场可用率并控制调用开销 |
| **ADR-3** | 下游工具化方式 | 双真实游戏下游：Unity 语义装配包（`GLB + semantics.json + 按 objectId 增量同步 C#`）和 Minecraft `.schem`（含通道净空反查） | ① 只导出静态 GLB/OBJ（放弃：丢掉了房间、碰撞和通道语义，进引擎后还要手工补齐）；② 自己写一个简易网页引擎（放弃：无法替代真实游戏生态） | 服务端不绑定重型引擎，通过语义清单和轻量 Editor 脚本把装配工作交接给真实引擎 |
| **ADR-4** | 协作并发与组网部署 | 单进程 Windows 主机 + Tailscale/LAN HTTPS + 单项目单写者租约（`X-WB-Context` 防旧页面误写） | 云端微服务 + 多人实时 CRDT 协同（放弃：3D 网格和 Manifold 布尔运算的并发合并过于复杂，也引入云主机运维和密钥托管问题） | 限制同一项目同时只有一人写入，换取数据一致、零云主机费用和个人密钥本地隔离 |

### 2.5 Change Log Since Part II / 自 Part II (Assignment 2) 以来的设计演进日志

| 阶段 / 版本 | 主要改动 | 改动原因 |
|---|---|---|
| **Part II / Assignment 2 (`4dcebc9`)** | 固定 A–F 流程、风格样例（`style042_delivery`）、初版任务图与 WIR 0.1 | 验证自然语言转结构化三维场景的可行性 |
| **C2.21 (`7033d88`)** | 空间关系前置分析、确认修改共享、分组建造、逐项复核与断点恢复 | 解决不同题材误走同一模板、单栋失败拖停整场的问题 |
| **C2.110 (`6da6cc3`)** | 限定范围的自然语言局部修改、候选对比与撤回、新版工作台 | 支持连续局部修改，避免每次改动都整场重来 |
| **C2.116 (`313f0af`)** | 多层建筑、选楼建室内、窗景采光改造、可步行地图与 33 个内置示例 | 从建筑外壳扩展到可进入、可漫游的室内楼层 |
| **C2.121 (`78323cd`，答辩演示版)** | 重构为 HTTP v2 四个应用服务、增加局域网/Tailscale 工作室模式、校园规划（青禾综合学校）与 Unity 6000.3.24f1 实机导入 | 支持多成员共用项目、大场景验证和前后端强契约 |
| **C2.122（答辩后修改，本提交）** | 新增 `wb/resilience.py` 容错状态机与离线故障注入 PoC；新增 Unity 语义装配包与 Minecraft `.schem` 双下游导出、API/UI 入口、UI 字体回退修复及 Windows 便携包 | 回应答辩时老师指出的串联误差级联与缺少下游工具两个问题 |

---

## 3. Prototype and PoC / 原型与概念验证说明

### 3.1 Repository, Portable Build & Run Instructions / 仓库、便携包与运行指南

- **GitHub 仓库**：<https://github.com/misaka15135/world_builder>
- **分支与 PR**：`feat/c2-122-resilience-downstream`（PR #2 指向 `simplification4class`，基于 C2.121 `78323cd`）
- **Windows 便携包**：`WorldBuilder-C2.122-win64.zip`（143.89 MB，已通过 `--smoke` 窗口冒烟检查，退出码 `0`）。解压后保留同目录 `_internal`，双击 `WorldBuilder-C2.122.exe` 即可离线运行。浏览 33 个内置示例和导出全部四种下游格式均不需要 Python、Node.js、Blender 或模型 API 密钥。

#### 从源码启动工作台（个人版与工作室试用）
```powershell
git fetch origin
git switch feat/c2-122-resilience-downstream
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest ruff
npm.cmd ci
npm.cmd run build

# 1) 个人浏览器模式（仅本机访问）
.\Start.cmd --browser

# 2) 工作室多人试用模式（创建两个试用账号，浏览器访问 http://127.0.0.1:8443/）
$Root = Join-Path $env:LOCALAPPDATA 'WorldBuilderStudio-Trial'
.\tools\Start-Studio.ps1 -DataRoot $Root -Action add-user -Username demo_writer
.\tools\Start-Studio.ps1 -DataRoot $Root -Action add-user -Username demo_viewer
.\tools\Start-Studio.ps1 -DataRoot $Root
```

#### 复现 C2.122 离线 PoC 与回归测试
```powershell
# 1. 容错状态机 4 组故障注入对照（输出 spec/reviews/C2.122-resilience-poc.json）
.\.venv\Scripts\python.exe -X utf8 -m tools.resilience_poc

# 2. 四场景一源四端导出与通道反查（输出 spec/reviews/C2.122-downstream-poc.json）
.\.venv\Scripts\python.exe -X utf8 -m tools.downstream_poc

# 3. 专项测试与接口契约校验
.\.venv\Scripts\python.exe -m pytest tests/test_resilience.py tests/test_downstream_export.py tests/system/test_http_v2.py tests/unit/test_workspace_boundaries.py -q
.\.venv\Scripts\python.exe -X utf8 -m tools.api_contract --check
npm.cmd test
```

### 3.2 Implementation Coverage & Explicit Boundaries / 实现覆盖范围与明确边界

| 维度 | 当前已覆盖（Covered） | 明确未覆盖（Left Out / Boundaries） |
|---|---|---|
| **场景生成与局改** | 自然语言整场规划（单室、多层建筑、校园、聚落）、按选区或描述定位修改、候选对比、撤回与正式提交 | 不模拟交通流、水流、物理破坏或 NPC 行为逻辑 |
| **容错与防级联 (C2.122)** | A/D/E 阶段确定性门禁、L1 限次自愈、L2 根因跨层回退（锁已通过项）、L3 振荡熔断与合法 WIR 白模占位、阶段快照、任务报告展示及离线故障注入基准 | 容错内核已接入 `Scheduler`、`Checkpoint` 与报告面板，但尚未全部替换 `wb/creation.py` 及 `urban/`、`composition/` 下的历史子分支；前端尚不支持 D 阶段鼠标直接拖拽白盒 |
| **游戏下游导出 (C2.122)** | WIR-C2 ZIP 迁移、GLB 2.0、OBJ-1、Unity 语义装配包（自动挂碰撞/NavMesh/按 `objectId` 增量同步 C# 脚本）、Minecraft Sponge v3 `.schem`（体素化净空检测与损失反查） | 不支持 Unreal 原生 `.uasset` 或实时 Socket 双向同步；C2.122 两个新下游在本机完成了二进制、NBT、ZIP、GLB 与 C# 契约读回校验，尚未在本机启动 Minecraft 客户端自动粘贴实走 |
| **协作与部署** | 本机桌面、单进程局域网 HTTPS 工作室、成员凭据隔离、单写者租约、`X-WB-Context` 防旧页面误写 | 未做跨物理设备的完整 Tailscale 业务联调，不支持多机集群部署或同项目多人同时编辑 |

---

## 4. PoC Evaluation / 概念验证与实测评估

### 4.1 PoC-1（C2.122 新增）：防误差级联容错状态机故障注入对比

- **验证问题**：把确定性门禁、L1/L2/L3 归因回退和白模占位接入调度后，能否在不多调用大模型的前提下挡住上游误差级联、掐断 `t12` 一类的振荡循环，并在局部无解时保住大部分有效场景？
- **评估方法**：用 `tools/resilience_poc.py` 构造 4 组对应历史真实故障的离线用例，对照原线性串联流程（Baseline）和 C2.122 容错状态机。用例 C4 把降级白模写进真实研究室 WIR-C2 场景，并执行完整 `Manifold3D SceneCheck` 验证几何合法性。
- **实测结果**（见 `spec/reviews/C2.122-resilience-poc.json`）：

| 故障注入场景 | Baseline（原线性流）结果 | Baseline 无效调用 | C2.122 处理路径 | C2.122 无效调用 | 对象保留率 | 场景可用 |
|---|---|---:|---|---:|---:|:---:|
| **C1 地块容量溢出** (`plot_overflow`) | 脏数据流入 E，构建反复失败后整场中止 | 7 | `D_LAYOUT` 门禁 0.03ms 拦截，L1 扩宽地块后通过 | **0** | 3/3 (100%) | 是 |
| **C2 水陆错位** (`water_land_conflict`) | 4 轮视觉复核后被 F 拒收，建筑仍在岸上/错位 | 12 | `D_LAYOUT` 门禁拦截，L2 按根因回退 `B_SITE`，锁定 `pier_01`/`market_01` | **1** | 3/3 (100%) | 是 |
| **C3 振荡死循环** (`oscillation_loop`) | 反复修改同一栋楼耗尽重试，停在 `incomplete_checks` | 15 | 首次 L2 回退；第二次识别相同失败签名，触发 L3 降级白模占位 | **1** | 4/5 (80%) | 是 |
| **C4 不可解局部冲突** (`partial_degradation_wir`) | 单个吊灯净空冲突导致整个研究室构建作废 | 6 | L1 自愈 1 次后触发 L3 降级，生成 `item_placeholder` 并通过 `SceneCheck` | **1** | 16/17 (94.1%) | 是 |
| **汇总（4 案合计）** | **可用率 0.0% / 对象保留率 0.0%** | **40 次** | **可用率 100.0% / 全部拦截级联** | **3 次 (−92.5%)** | **92.86%** | **4/4** |

- **对设计的结论**：把占地容量、水陆边界和净空检查做成不到 0.1 ms 的本地程序校验，比让 LLM 自己反复反思稳定得多，也更省费用；L3 白模占位则避免了单件冲突拖垮整场。

### 4.2 PoC-2（C2.122 新增）：一源多端双真实游戏下游验证

- **验证问题**：同一份 WIR-C2 工程能否在不依赖外部重型引擎的情况下，同时导出 Unity 语义装配包与 Minecraft `.schem`，通过 100% 离线读回核验，并在方块化后找出阻塞通道的原对象？
- **评估方法**：运行 `tools/downstream_poc.py`，对 4 个内置 WIR 场景（研究室 `lab`、河谷景观 `landscape`、精细建筑 `architecture`、206 对象的 `parametric_aster`）做四格式导出与读回检验，并向 `lab` 南门通道注入低垂吊灯反例（`lamp_low_counterexample`）。
- **实测结果**（见 `spec/reviews/C2.122-downstream-poc.json`）：

| 内置 WIR-C2 场景 | 对象数 | GLB 2.0 (耗时) | Unity 语义包 `.zip` (节点/出生点/耗时) | Minecraft `.schem` (方块尺寸/非空方块/调色板/耗时) | 四端读回 |
|---|---:|---|---|---|---|
| **lab**（研究室） | 16 | 402 KB (80.5 ms) | 120 KB · 16 节点 / 1 出生点 (109.0 ms) | 9×6×7 · 160 方块 / 5 类 (71.3 ms) | 全部通过 |
| **landscape**（河谷景观） | 15 | 6.66 MB (602.2 ms) | 758 KB · 15 节点 / 1 出生点 (911.8 ms) | 160×12×120 · 14,244 方块 / 6 类 (985.2 ms) | 全部通过 |
| **architecture**（精细建筑） | 13 | 12.40 MB (1.28 s) | 1.35 MB · 13 节点 / 1 出生点 (1.88 s) | 76×17×66 · 12,021 方块 / 4 类 (1.61 s) | 全部通过 |
| **parametric_aster**（星港） | 206 | 2.72 MB (638.2 ms) | 495 KB · 206 节点 / 70 室 (797.8 ms) | 14×10×20 · 1,509 方块 / 9 类 (793.2 ms) | 全部通过 |

- **实测发现**：
  1. 通道反查准确标出了注入的 `lamp_low_counterexample` 侵入 `south_door_aisle` 共 8 格（坐标 `[3,1,3]..[4,2,3]`），同时也发现原 `lab` 中 `chair_02` 在 1 米网格取整后边缘擦入通道 2 格。这说明体素离散化带来的通道误差确实需要导出器显式报给用户。
  2. 初版纯 Python 逐体素 VarInt 编码在大场景上超过 30 秒，改成 NumPy 分桶采样和 `palette < 128` 单字节编码后，32 万三角面的 `architecture` 导出加 NBT 读回降到了 1.61 秒。

### 4.3 PoC-3（C2.121 课堂演示验证）：书店修改、校园规划、室内改造与 Unity 实机导入

- **书店连续修改与 Unity 6000.3.24f1 实机导入**：在工作台完成一次 DeepSeek 生成与三次连续局部修改后，用 Unity 6000.3.24f1 和 glTFast 6.20.0 导入同一 GLB，展开层级、保存并重开，场景尺寸 `16.000 × 8.773 × 14.000 m` 及渲染器数量前后一致。
- **大型场景与室内改造**：以“帮我设计一所学校”生成青禾综合学校（193×144 m，7 栋建筑、2 处运动场、8–9 条步道，边界容差 1 mm；Unity 读回 145 个节点与 134 个网格实例）；选中校园图书馆完成一、二层室内改造与座位落位统计。
- **工作室迁移与 F 代理拦截**：Windows 主机与 VMware 浏览器双账号完成停机恢复与编辑权交接；校园屋顶改色意外波及入口雨篷时，审查代理 F 识别并驳回了该候选。
- **便携版冒烟与自动回归**：`WorldBuilder-C2.122.exe --smoke` 退出码 `0`；新增容错与双下游单测、HTTP v2 系统测试、59 项前端测试和 `ruff` 静态检查均通过。

---

## 5. Progress toward the Production System / 迈向生产系统的进度与路线图

### 5.1 Current Maturity Matrix / 当前完成度评估

| 能力域 | 当前成熟度 | 已完成内容 | 距离生产级的主要差距 |
|---|---|---|---|
| **源数据与几何校验** | 85% | WIR-C2 格式、Manifold3D 闭合与碰撞检查、修订与阶段快照 | 大场景分块流式加载与持久化几何缓存 |
| **容错多代理调度 (MAS)** | 70% | A–F 角色分工、HTTP v2 异步任务、C2.122 容错状态机与离线故障注入验证 | 把 `GateValidator` 接到 `wb/creation.py` 及所有旧生成分支；前端补齐 D 阶段白盒拖拽 |
| **游戏下游工具链** | 65% | GLB/OBJ + Unity 语义装配包 + Minecraft `.schem` 通道反查 | 封装成标准 Unity UPM 插件或 Blender Add-on 实时拉取，补齐灯光烘焙与动态触发器 |
| **协作部署与运维** | 60% | 单主机 HTTPS/Tailscale 方案、单写者租约、凭据隔离、Windows 便携包 | 跨物理设备联调、多角色权限管理与可水平扩展的后台任务队列 |
| **代码库结构卫生** | 50% | 清晰的应用服务层 (`wb/application/`) 与封闭 HTTP v2 契约 (`wb/http/`) | `wb/` 根目录平铺 160 多个场景特化文件，需要按通用约束与插件注册表收敛 |

### 5.2 Practical Plan toward Production / 分阶段工程演进计划

1. **第一阶段（1–2 个月：架构收敛与容错全量接入）**：把 `wb/` 下 160 多个特化文件整理成统一的约束原语和 Skill 注册表，让所有生成分支都经过 C2.122 `ResilienceController` 门禁，同时在前端加上 D 阶段 2D/3D 白盒拖拽调整。
2. **第二阶段（2–3 个月：引擎实时桥接与无头调用）**：把 `WorldBuilderAutoSetup.cs` 打包成 Unity UPM 插件，支持直接从本地 HTTP v2 拉取新修订做热更新；同时提供 CLI 或 MCP 接口供外部管线调用。
3. **第三阶段（3–6 个月：多机协作与实机自动回归）**：完成异机 Tailscale/LAN 联调，拆分无状态网关与独立建模 Worker，并在测试机上补齐 Unity 与 Minecraft 实机自动加载验证。

---

## 6. Agentic Development Reflection / 智能体辅助开发与 Harness Engineering 反思

### 6.1 How Agentic Development Was Used / 开发与验证方式
Part III 的原型迭代、测试编写和实验分析大量使用了编码代理（Codex 与 Antigravity）。为了防止 AI 写出的代码带入隐蔽回归，我们把每次改动绑在自动检查上：代码必须通过 `ruff`、`pytest`、前端 `node --test`、`tools.api_contract --check`（校验后端 Pydantic 模型、OpenAPI 和前端 `ui/routes.json` 一致）、`Manifold3D` 几何检查以及便携包 `--smoke` 启动测试。

### 6.2 What Worked vs. What Did Not / 有效做法与实际踩坑
- **有效的做法**：
  1. **契约先行**：后端用封闭的 Pydantic 模型自动生成 OpenAPI 和前端路由表，跨前后端改动时很少出现字段名对不上的问题。
  2. **离线可复现测试**：用内置 WIR 示例和合成故障注入验证几何、导出和容错逻辑，不用每次调试都调在线模型，结果也方便复测对比。
  3. **阶段交接文档（`HANDOFF_C2_122.md`）**：在不同编码代理（Codex 与 Antigravity）之间切换时，把当前阶段进度、改动文件和测试结果写进仓库根目录的交接文档，能直接接续上一步工作。
- **遇到的问题**：
  1. **测试通过不代表真实场景没问题（课堂答辩核心反思）**：Codex 写测试很快，但团队仍要核对测试条件本身是否符合实际。例如，脚本算出了青禾校园 8 条步道的中心线都绕开了建筑，但要判断整条路能否通行，还必须把路宽也算进去。
  2. **按问题打补丁导致模块过多**：C2.21 到 C2.121 迭代很密，每修一个题材缺陷容易顺手新建 `.py` 文件，导致 `wb/` 根目录堆出 160 多个文件，后面想统一加全局门禁时改动面变大。
  3. **隐性环境与字体问题**：编码代理用了 Python 3.13 新增的 `ntpath.isreserved`，在 Python 3.12 环境和便携版启动时直接报错（被 `--smoke` 抓出来后补了兼容逻辑）；另外工作台 90 KB 子集字体不包含 C2.122 新增的中文文案，导致界面出现混排字体，已在 `ui/style.css` 里把系统字体提前修复。

### 6.3 Harness Engineering Experience / Harness 工程体会
这轮开发最直接的体会是，AI 代理写代码和运行时调用模型都离不开外围的确定性约束（Harness）：
- **开发期护栏**：`api_contract` 校验、`Manifold3D` 实体检查和 `--smoke` 窗口冒烟，能在几十秒内把版本兼容问题和性能瓶颈暴露出来。
- **运行期护栏**：C2.122 的 `ResilienceController` 相当于运行时的确定性护栏——用零 LLM 门禁拦截脏数据，用失败签名去重掐断 `t12` 式反复修改，用合法白模占位保证局部失败不拖垮整场。代码守住硬约束，模型只负责高层语义决策。

---

## 7. Open Issues and Risks / 未决问题与潜在风险

| 类别 | 问题描述 | 风险等级 | 现状与缓解措施 |
|---|---|---|---|
| **容错全流程接入与代码收敛** | C2.122 容错状态机已接入 `Scheduler`/`Checkpoint` 并通过离线 PoC 验证，但 `wb/` 根目录 160 多个旧模块尚未全部切到统一门禁入口 | 高 | 核心逻辑已独立封装在 `wb/resilience.py`，后续按第一阶段计划逐步统一接入并清理旧模块 |
| **系统方位推断误判** | 课堂展示提到的遗留问题：系统偶发把代理自己补的方位当成用户的硬性要求 | 中 | 在 `spatialPlan` 中分开记录用户原话与代理建议，并用完整场景复测规则 |
| **主观美术与语义验收** | 尺寸和净空可以用代码核对，但建筑年代感、产业特征和整体美观度仍需人工查看 | 中 | 保留正式与候选同视角对比以及 Q 视觉复查，把定位集中在“可玩语义白盒” |
| **下游实机自动化验证缺口** | 本机没有安装 Minecraft 客户端和 Unity 编辑器，C2.122 两个新下游目前只完成了 NBT、ZIP、GLB 和 C# 脚本的离线读回校验 | 中 | 已产出标准格式文件和导入说明，待在装有 Unity/Minecraft 的机器上补做实机录屏复核 |
| **跨设备组网与模型波动** | Tailscale 异机完整业务联调尚未开展；外部模型限流、截断和计费波动仍会影响生成体验 | 中 | 已做凭据隔离、人工确认门和 C2.122 门禁止损（减少 92.5% 无效调用） |

---

## 8. AI Tools Reflection / AI 工具使用与批判性评估

| AI 工具 | 在项目中的分工与贡献 | 优势 | 局限性与踩坑 | 客观评估（质量/可靠性/可用性） |
|---|---|---|---|---|
| **DeepSeek API（运行期模型）** | 承担系统内部 A–F 多智能体的需求整理、规划、局改与复核 | 费用低，中文空间描述理解较好，支持结构化 JSON，适合多轮试错 | 复杂几何推理容易跑偏，长串联请求会出现截断或如 `t12` 的参数振荡；纯文本模型看不到画面 | 可用性高，但不能单靠模型自己保证正确，必须配合本地几何检查和阶段门禁 |
| **Codex（开发期编码代理）** | 承担 Part II 到 C2.121 的大部分代码编写、前端工作台、3,700+ 测试和迭代验证 | 端到端写代码和补测试很快，适合按明确需求推进功能 | 连续修复具体问题时容易堆出过多独立补丁文件；写出的测试可能漏掉物理常识（如只测步道中心线不测路宽） | 提效明显，但模块划分和测试条件是否贴合实际仍需人来把关 |
| **Antigravity / Gemini（架构分析与 C2.122 精化）** | 协助分析答辩反馈、收敛设计方案、编写 C2.122 容错状态机与双下游导出、运行 PoC、定位性能与打包问题并整理最终提交稿 | 适合跨模块权衡分析、故障排查与性能优化（如将体素导出从 >30s 降到 1.61s） | 初次改写陌生仓库时容易猜错内部辅助函数入参（如 `material()`、`basic()`），需要立即跑单测修正 | 配合自动化测试和交接文档使用时可靠性较好，能与 Codex 顺畅衔接 |

---

## 9. Team Member Contributions / 团队成员分工与贡献

> **Team 20（System Analysis and Design）**：共 3 名成员。以下分工依据 Git 提交记录、课堂答辩演示包及 Part III 实际工作整理。

| 成员（学号） | GitHub 账号 | 在设计、开发、评估与交付中的主要贡献 | 代表性成果与分支 |
|---|---|---|---|
| **张昊** (`2452770`) | `misaka15135` | **总体架构与核心系统主程**：负责 WIR-C2 核心模型、MAS 调度与多层室内/校园/城建生成器、HTTP v2 工作室服务端、自动化测试体系、书店 Unity 6000.3.24f1 实机导入验收及 Team 20 课堂答辩交互演示包制作 | `simplification4class` 主线迭代（C2.21 → C2.121）、`WorldBuilder-Team20-Presentation`、Unity 实机与校园/室内实测 |
| **冉晋臣** (`2452775`) | `Rejoice-11` | **规划修复、在线模型实测与质量验证**：负责 DeepSeek 在线实测评估（`codex/deepseek-live-eval`）及 C2.21 空间规划、局部断点恢复与清单复核修复（`simplification4class-fixes` / PR #1），参与多题材场景对比测试与设计评审 | `codex/deepseek-live-eval`、PR #1 (`simplification4class-fixes`)、多题材生成评估与复测记录 |
| **宋博文** (`2453953`) | `SupexVoid` | **渲染创新拓展与答辩后 C2.122 精化交付**：探索真实 GIS 校园生成与 PBR/物理天空/动态水面渲染分支；针对课堂答辩反馈落地 C2.122 防误差级联容错状态机、Unity 语义装配包与 Minecraft `.schem` 双下游导出、离线故障注入与导出 PoC 评估、Windows 便携包打包冒烟及 Assignment 3 最终提交材料整理 | `feat/gis-multitarget-innovation`、PR #2 (`feat/c2-122-resilience-downstream`)、`WorldBuilder-C2.122-win64.zip`、Assignment 3 最终提交包 |
