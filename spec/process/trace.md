# 需求追踪矩阵

WB-RTM　C2.108　2026-12-27

[来源](elicitation.md) → [需求与用例](../requirement_spec.md) → [分析](../requirement_analysis_spec.md) → [子系统](../design/outline_design_spec.md) → [详细设计](../design/detailed_design_spec.md) → 实现与验证 → [现场验收](acceptance.md)。

每行列一个代表性检查和一个主用例。R11 由 S01 负责登记，S04 负责资产。N11 还需运行契约和本矩阵检查。功能通过的范围以[验证报告](verification.md)为准。需求的其他证据见[测试设计](testing.md)。

| 编号 | 判据 | 来源 | 用例 | 分配 | 详设 | 主要实现 | 自动检查 | 验收 |
|---|---|---|---|---|---|---|---|---|
| R01 | 授权与配置 | S1 | UC01 | S01 | 3.1 | [wb/application/settings.py](../../wb/application/settings.py) | `tests/system/test_http.py::test_probe_authorization_and_projection` | AT01 |
| R02 | 切换与重开 | S2 | UC02 | S01 | 3.3 | [wb/application/projects.py](../../wb/application/projects.py) | `tests/system/test_http.py::test_concurrent_switches_expose_whole_snapshots` | AT02 |
| R03 | 选中对象与构件 | S2 | UC03 | S01 | 3.6 | [ui/scene-index.js](../../ui/scene-index.js) | `tests/test_c2.py::test_projection_and_transform` | AT03 |
| R04 | 正式决定 | S2 | UC04 | S01 | 3.4 | [wb/project.py](../../wb/project.py) | `tests/acceptance/test_creator.py::test_edit_accept_reopen_export` | AT04 |
| R05 | 按资料授权 | S2 | UC05 | S02 | 4.1 | [wb/application/knowledge.py](../../wb/application/knowledge.py) | `tests/system/test_http.py::test_projects_knowledge_and_draft` | AT05 |
| R06 | 验证精确参数 | S2 | UC06 | S02 | 4.3 | [wb/study.py](../../wb/study.py) | `tests/test_c2.py::test_failed_trial_and_disabled_skill` | AT06 |
| R07 | 场景生成 | S1 | UC07 | S03 | 5.4 | [wb/creation.py](../../wb/creation.py) | `tests/test_c2.py::test_full_replay` | AT07 |
| R08 | 修改范围 | S2 | UC08 | S03 | 5.4 | [wb/scene.py](../../wb/scene.py) | `tests/test_composition.py::test_family_edit_is_atomic_and_scoped` | AT08 |
| R09 | 样件登记 | S2 | UC09 | S04 | 6.1 | [wb/application/assets.py](../../wb/application/assets.py) | `tests/system/test_http.py::test_catalog_preview_and_stale_sources` | AT09 |
| R10 | 双格式导出 | S5 | UC10 | S04 | 6.5 | [wb/application/delivery.py](../../wb/application/delivery.py) | `tests/acceptance/test_creator.py::test_edit_accept_reopen_export` | AT10 |
| R11 | 共享库独立性 | S3 | UC11 | S04 | 6.3 | [wb/asset_source_settings.py](../../wb/asset_source_settings.py) | `tests/test_mas_assetlib_mount.py::test_mounted_discovery_and_materialization_without_source_writes` | AT11 |
| R12 | 分室试建 | S3 | UC12 | S03 | 5.6 | [wb/storey_studio.py](../../wb/storey_studio.py) | `tests/test_storey_studio.py::test_veto_keeps_the_exact_original` | AT12 |
| N01 | 重开一致性 | S2 | UC02 | S01 | 7.1 | [wb/project.py](../../wb/project.py) | `tests/test_c2.py::test_loading` | AT02 |
| N02 | 非授权变化为零 | S2 | UC08 | S03 | 3.4 | [wb/scene.py](../../wb/scene.py) | `tests/test_c2.py::test_scope` | AT08 |
| N03 | 来源与参数证据 | S2 | UC06 | S02 | 4.3 | [wb/study.py](../../wb/study.py) | `tests/test_c2.py::test_full_replay` | AT06 |
| N04 | 标尺与实际导入 | S1 | UC10 | S04 | 6.5 | [wb/obj.py](../../wb/obj.py) | `tests/test_c2.py::test_glb` | AT10 |
| N05 | 按域名隔离凭据 | S1 | UC01 | S01 | 3.2 | [wb/model.py](../../wb/model.py) | `tests/unit/test_services.py::test_provider_credential_isolation` | AT01 |
| N06 | 写集与配额 | S2 | UC07 | S03 | 5.3 | [wb/tasks.py](../../wb/tasks.py) | `tests/test_c2.py::test_late_and_limits` | AT07 |
| N07 | 属性、重绘和漫游 | S2 | UC03 | S01 | 3.6 | [ui/preview.js](../../ui/preview.js) | `tools/workbench_bench.py --fly` | AT03 |
| N08 | 无预览导出 | S2 | UC10 | S04 | 6.5 | [wb/export.py](../../wb/export.py) | `tests/system/test_http.py::test_catalog_preview_and_stale_sources` | AT10 |
| N09 | 显示独立 | S2 | UC03 | S01 | 2.4 | [wb/application/view.py](../../wb/application/view.py) | `tools/ui_check.py` | AT03 |
| N10 | 传输边界 | S5 | UC01 | S01 | 2.1 | [wb/http/api.py](../../wb/http/api.py) | `tests/system/test_http.py::test_http_boundary` | AT01 |
| N11 | 契约和依赖 | S4 | UC02 | S01 | 1.1 | [wb/application/workbench.py](../../wb/application/workbench.py) | `tests/unit/test_services.py::test_layer_dependencies` | AT02 |

`.venv/Scripts/python -X utf8 -m tools.check_trace` 检查编号集合、重复项、用例、来源、子系统和设计小节，解析测试函数并核对验收步骤。路径从仓库根目录计。工具脚本使用 `python -m tools.模块名` 运行。新增或拆分需求时保留原编号的变更记录。
