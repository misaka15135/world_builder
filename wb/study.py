from copy import deepcopy
from time import monotonic

from .common import canonical, digest, fields, require, uid
from .geometry import RANGES, check_input
from .library import check_references, check_skill, check_trial, now
from .model import InvalidReviewReply

SKILL = "brass_ring@1"


def review(run, context):
    if context.get("pendingReviews") or context.get("confirmedAlternatives"):
        context = dict(
            context,
            pendingScope="pendingReviews 为保留稿待复核事项。confirmedAlternatives 也可能含未解决的警告，不能视为用户豁免或已实现。按原话、确认字段和当前实物逐项复核，不能用其他区域的通过替代。",
        )
    spatial = "复核意图、确认参数与实测结果。在 arguments 中填写布尔值 pass 和字符串数组 issues，存在缺口则 pass 为 false 并逐项列举。保留空间是 minM 到 maxM 的三维净空体，净高为两者 Z 之差。spaces 是逐件网格与该空间的最大相交体积，超过 1e-12 立方米才判侵入。桥面、地板可以位于保留空间下方。若有 arrangement，它列出所有实例的总数和底面中心坐标范围，toolCounts 是单件的展开工具数量。"
    if context.get("evidence", {}).get("gameAccess"):
        spatial += " 如有 windowCheck，windows 为实建并安装透明玻璃的窗洞数，clear 为穿过当前建筑的透景抽检通过数，originalBays 仅表示借用原窗带的数量。新增窗与借用窗的窗框均按洞口建造。该检查不代表日照时长、无遮挡天空或采光照度。"
        spatial += " gameAccess 是从已构建的室外游戏地图测量。counts 是实际实例数，places 对应具名地标及实测高度，routes 的 stops 为路线经过的地标观察位置，clear 表示静态通行包络与地物、桥体检查通过，samples 为地表支承抽样数，maxGrade 为最大坡度比。跨河桥通过 bridge 及水域实测核对。仅核对要求的室外关卡、路线与气氛，不推断实现实时玩法。没有要求到达全部地点的每一条路线可以只经过部分地点。检查地点之间有无所要求的连通或先后关系，路线的子段也可以使用。需要具体地形、密度、环线、色彩或设施时，应以实测数量、已核验材质、位置及反馈为准。"
    if context.get("evidence", {}).get("landmarkProof"):
        spatial += " landmarkProof 是当前地标逐层实建网格和入口前场实测。将其与匿名首层观察逐项对照。盲辨未能确定的物件可由同一房间的实建组件组合佐证。房名或意图不能替代物件，缺少依据仍须报告。街道到入口用 approach 核验，首层室内视图未覆盖室外。inventory_only 只比对可选外部资产，命中数不代表场内数量。"
    if context.get("finishPalette"):
        spatial += " finishPalette 为最终实例实际绑定的色板释义和 sRGB 底色。按该表理解材质键，不能凭英文键推断木种。例如 pine 指墨绿色。是否应用到指定部位须结合 componentEdit 或目标对象的实际改动。"
    if context.get("settings", {}).get("generator") == "OpenLand-1":
        spatial += " 纯景观不要求建筑或车行路网。measurements 记录实建地表。树木、岩石和水面整合在地表网格。roads 只统计车行道路。田间土路看 pathLengthM，pathGroups 为不跨水的连续片数。channelLengthM 仅为田间沟渠长度，不代表通水。terraceReliefM 是田面高差，reliefM 是地形高差，streamWanderM 是河心横摆。若原话要求山地、层叠、弯曲、沟渠或小路，对应实测为零或缺失时应指出。"
    if context.get("settings", {}).get("generator") == "Compose-1":
        if context.get("sceneView") or context.get("evidence", {}).get("meshParts"):
            spatial += " boundaryGapM 是每件实物外廓至房间三侧内边界的净距，单位米。按实测距离核对靠墙、窗边关系。"
            spatial += " meshParts 是现存网格内的组成部件，组合物内的配件直接按网格核对，不能要求另有独立实例。seating 来自最终世界变换，centerDistanceM 是桌椅中心距，facingCosine 越接近 1 越正对桌子，null 表示未知。独立室内的南侧整体开敞，入口宽度由实测通道保证，不能当作建有门扇。sceneView 是实物剖视，仅核验图内可见陈设，不能从剖视推断被裁去的墙窗或预览光照。"
        spatial += " supportedProcesses 为工具、工件和支承实测齐备的操作台数，按工序区分。plane 手刨加工、join 木槌凿子组装、draft 制图、cut 尺刀裁切、paint 调色画笔。benchLocations 为各台实际中心（整栋局部，X东Y北，米）和工序，designGroup 是小组设计名。sample 为有承托的小作品部件数和外廓，不能单凭数量判断造型。supplyRacks 是备料架，taskLights 仅计灯具模型。这些是可选工具编号，只按用户点名工序核实，不要求集齐，不适用的行业严禁据此要求补装。不可把未实现的特定工具或光效判为已交付。"
        if context.get("evidence", {}).get("entryCourt"):
            spatial += " entryCourt 是外部附体，meshMatched 表示主入口前场网格与配方对应。wing=porch 是有柱和顶盖的入口门廊，pergola 是花架，bay 是侧屋。只核对实际网格，不从建筑室内的数据推断附体。"
        spatial += " streetFront 实测 openingsM 是首层临街窗宽，shadedBays 是带篷开间数，displayParts 为外窗展品部件数，indoorCounters 为室内陈列柜数。entryView 是从门内单点到每个柜面四角的包围盒遮挡抽查。clearCorners 表示未遮挡角点数，零表示视线尚未证实。不可由此断言整柜可见或动线可达。"
        spatial += " capacityChecks 按实建桌面、座位、工作台分室统计，people 是可用人数，stations 为独立活动组数，不能按工具组数代替人数。"
        spatial += " spaceChecks 按实际分室编号核对明确房名与独立门洞。缺少指定空间时不得以家具达标或设计说明代替。"
        spatial += " relationChecks 为同室家具实测，quote 非空是原话，空串为推断偏好。gapM 为实物组平面包围盒净距。"
        spatial += "plan.fixedSite 为 false 时，允许场地超过估算尺寸以容纳构件，保留明确要求的原型尺寸和净空。reserved 为空即无附加保留空间。如含 componentEdit，依据当前实例和改动测量判断目标，初始 plan 仅用于追溯。rows 表示按正交等距行列排布，spine 是书脊烫金，frame 是包边，sign 是标牌。建筑 measured.rooms 是各室中心陈设在建筑局部坐标中的实测包围盒，altar 通常为 display_dais 展台，零售首层可为 displayCounter 陈列柜。"
    spatial += " relationChecks 中 quote 为空的条目是代理推断的偏好，不能据此认定违反用户要求。用户接受的部分新增只复核接受范围，原缺额在提示中保留。"
    if context.get("settings", {}).get("generator") == "Urban-1":
        spatial += " openAreas 的 channelLengthM 是用地内部已经建出的沟渠长度，不是沿河码头，不要求另有 waterfront 记录。vented 具有隔潮墩、临空仓室、板条护面、出货门与阶梯，只表达构造，未模拟空气流动。stilt 是实建架空层和楼梯，tower 是带环廊的小塔。features 中 court 要求围合露天院心，highPoint 是在主厅旁突出的小塔。以实建翼楼和用地测量为准。"
        spatial += " waterfront 的 instances 按已验证水面上的实际设施列出，vessel 为独立船，pier 为栈台，pierId 指对应靠泊位置。请对照 requested 核实数量与形式，不能拿地标名称代替水面设施。access=bank 仅登岸，未核实街道连通。"
        spatial += " openAreas 单独列出非建筑区域。areaM2 是实际占地，channelLengthM 是田间静态干支沟长度，与主河道 water 独立，pathSpanM 是地块内路径长度。uphill 是由低到高方向，terraceLevels 是独立田面标高数，terraceReliefM 是最高与最低田面高差，stairSteps 为跨田石阶数，不能以 fields 或 rows 替代实际高差。"
        spatial += (
            " water.riverWidthM 和 terrain.waterM 仅表示贯穿河道宽度。"
            "coastalAreaM2 是地形岸线外水域面积，terrainWaterTriangles 是地面网格中实际水面材质的三角面数。"
            "河宽为零不代表没有水域。岸边有水不代表已经建造了用户要求的独立设施。"
        )
        spatial += " Urban-1 提供城市外观。plan.landmarks 为明确要求，普通背景建筑和沿街设施另计。landmarks 为重点建筑实测，同款分组时 count 为实建数、instances 逐栋列出 [编号,东坐标,北坐标]，sightlineCount 超过8时 sightlines 仅列最易遮挡的8栋，landmarkItems 为独立指定物。普通路网 roads.x为南北路，roads.y为东西路。出现 relief 时按谷地局部坐标解释，along 顺河，across 横渡，fly 为高架线路的1起始序号，0 表示只有平桥。levels 是地面及独立高架层数，elevation 给出实测地形高差、依坡地基、匝道坡度与各层相对高差。三层立交的上层沿纵线敷设，fly仅表示第一条横向高架。水岸、丘陵与桥梁是跨区资产，不重复列入地标。视觉评价提出的审美建议不是硬性指标。view来源于实际网格像素测量，coverage 为优化目标非硬约束。bottomCenterM 是贴地底面中心。分区 center 是百分坐标的影响中心，非硬边界。街网预留由地块分割检查，若用户未要求额外净空则 spaces 为空。"
    guide = (
        spatial
        if "spaces" in context.get("evidence", {})
        else "复核提供的全部硬要求、引用和实测。在 arguments 中填写布尔值 pass 和字符串数组 issues。存在未满足项时 pass 为 false，issues 列出具体冲突。装饰肋及吊索是原创选择，无需资料证明。通道和南门为不可见保留空间，净高是下限，bottomM >= minimumM 即合格。投影重叠但满足净高的物体已记录在 checks，无需再列出，不属于冲突。请按本地实测结论核实缺失要求。drop_m 已量至灯具最低点，底部Z=挂点Z-drop_m，环水平，绝不再扣半径。旧配方可保留。"
    )
    if context.get("incompleteChecks"):
        guide += " incompleteChecks 是当前网格未完成的核查，须如实说明哪些原话仍缺证据。缺证不等于缺实物，不得添加未要求的视线、路线或体验。"
    if context.get("trailAccess"):
        guide += " trailAccess 仅对应本次保留地表。按 gapIds 分清路间和岸距。samples.hitCount、centerHits 分别为全部及路心命中点，unsupported 为缺测点。hits 是摘要，不能按行数计命中。只核实用户要求的通行关系，未要求抵岸时不得强加。"
    if context.get("floorObservations"):
        guide += " transfer 是正式稿实测，只有 quoted 引文和原文对应时才核验指定先后。proposed 为自拟，walkingVerified 仅核对选定两面间空手步行，不能证明拿取、携带、交还或视线。"
        guide += " 有 existing 时对照匿名辨认与原话要求的结构和尺度。旧物有相近功能不代表符合具体形式。stationView 只核实实际站位的操作面取样，sampled 为 false 时不可认定操作面可见。区分到达、操作、进门可见。"
        guide += " journey 是用户明确区域关系的独立复核。passed=false 时必须报告硬要求未证实。routeStatus=notRequired 表示未要求途经，不得增设经过某区域、看见或走到的要求。普通通行 routeVerified 不能代替指定顺序及方位。"
        guide += " 独立复核首层 floorObservations，核对 query 引用、实物目标和原话。floorParts 给出首层各房间实建零件，逐室核对能否开展对应活动，不能用房名或通用家具证明专门用途，也不要强制未点名的特定器具。views 的 visiblePx 为实际可见像素，projectedPx 为取消遮挡后的面积。scan 允许进门正看和左右转头，forward 仅看 passage，threshold 门外，verify 为补充眼点。零像素不可判可见，少量像素不能证明可辨。查视线时同时区分看见几何和看见点名的内容物，不能用另一类内容物充数。access 的 reached 只证明按记录宽度到达使用面构件前方，不保证实际动作，blocked 或 unverified 不可判通行满足。accessOnly 为 true 时按路径节点、站位和通过的房间边界核验入口到达，不增加看见、落座或操作等原话没有的硬要求。若与用户原话冲突，报告范围不符。activityEvidence.hard 是用户引句，design 只是代理的活动分析。query.tool 为 unbound 时无有效绑定，不得判视线已满足。有 corePaths 时 visiblePx 为选定核心构件可见量，groupPx 仅作对照。要根据整个房间、使用者及实际接触面核实目标，不能用同组附属物或其他人的使用面代替。若有 addition，supplement 是追加前的补证，addition.observed 和 floorParts 是当前实物。detail.boxesM 依次为静态长方体的中心XYZ、三轴尺寸、材料，局部东、北、上，单位米。不能推断存在未见的机械功能。若提供 supportOn，按 localM 同序核查组内支承，序号从1起，0为地面。localM 各行依次为横向、纵向中心，底高，宽，深，顶高（米），朝墙为纵正。frontRectM 是该组正面0.9米深的平面抽查区，blockedBy 是侵入的低位实物组。区分装配自身承托的物件与相邻组，不把自拟旧家具作为唯一允许的支承。"
    if context.get("evidence", {}).get("streetPath"):
        guide += " streetPath.driftM 是实建主街平面横移米数，正值沿街左偏，负值右偏。riseM 是沿轴正方向向东或向北的终点减起点高程。streetGrade 的 pointsM 为里程和高程，沿线门前台地平坦，坡段相接。requestedM 是建议值，原话未指定数值时按实测方向和有无纵坡核对，不能把建议值当作硬要求。streetLots 的 doorstep 在 meshMatched 为真时，backedBenches 为实建门外靠背长凳数，planters 为花箱数。pocket 是街侧独立休憩空间。streetBearings 的 actual 是楼栋中心相对主街的真实侧别，uphill 为实测上坡方向，down 则与之相反，原话、实测优先于楼名。restArea.meshMatched 为真时含花池和实测坐凳组。"
    if context.get("evidence", {}).get("streetInteriors"):
        guide += " streetInteriors 是从逐户实存网格量取的设备证据，wash、repair、parcel 的 units 分别为滚筒、带台钳的维修台和四层包裹架数量。assemblies 中 plannedGroups 是选型的组数，completeGroups 为实测完整组数，partsPerGroup 是每组实测零件，eachAtLeast 是单组构造条件，不能当作要求的设备组数。层板数与架数分别核对。不要将已满足的项目写入 issues。seats 为等候座位数，不能推断进深。throughBandM 为室内前后直线净带抽查，不证明室外路线。indoorCounters 只统计展售台与室内陈列柜，普通交接台与操作台另计。displayParts 是外窗陈列部件数，与后场库存分开。逐户先核对 name 与实际设备用途和时代是否一致，尤其不能把非电器的工作当作电器维修。craft 的 operations 是从同组台面和工具核实的工序，stitch 缝制、throw 拉坯、cut 裁切、join 木件装配、plane 刨削、paint 手绘、draft 制图，racks 是完整备料架数，screens 是围帘组数，不等于独立房间。按原话逐项核实，未指定的附加设施不作硬要求。"
        guide += " shop 中 activities 按成组构件实测，centerM 是本栋局部中心，负Y朝街。customerCounter 是对客柜台，racks 为四层备货架数量，seats 只计等候座。centerClearM 为室内中线净带抽查，rearDoor 为背门，两者均有时才计 throughBandM。activities 中 model 是按物件主视图分层制作的带衬板立体展示模型，parts 为设计的零件，scale 为相对原物的正面缩放。可用于展示与挑选，不能当作可操作实物。sampleParts 只证明陈列实体数量，sampleLabels 是设计意图，不能据此推断形似或机器功能。每个工位独立验收，勿以房间列表为空判定缺少已实建的操作台。核对原话中的分区与独立房间，开放厅的工作位和对客柜台可以由位置分区。室内可见与从街上透窗可见是两种要求。没有明确街外视点时只查室内实物，不强求室内工位临窗。勿自行要求封墙、后门、独立进货道或指定方位。"
    if context.get("evidence", {}).get("buildings"):
        guide += " 先按 retainedFloors 逐层检查实际网格，列出的部件来自最终编号和三角面。floorObservations 只抽查第一层，不能用它判定其他层缺项。门外没有看见某物只说明当时的视线，除非用户要求从该处可见，否则按该物实建情况判断。stairs.wallGapM 为实建踏步与同侧墙内表面间距。displayWindows 为首层立面玻璃实测，不代表室内可见范围或真实光照。"
        guide += " interiorLevels.spaces 中 partitionCells 为本室实体隔断构件数，opening 是朝公共通道一侧的开口类型。open 不取消与侧室之间的隔墙，door 指室内常规门洞，建筑外门数不能用来判断内室数。spaceChecks 的 separate 是请求的分隔条件，false 表示用户未要求带门，不能据此断言没有隔断。核实房间位置看实际 location 和 passed。furnitureChecks 中 band 指本层前后分区，centersYM 是实测本地纵坐标，前负后正。只按原话与用户确认稿验收，勿把设计参考的其他建议列为硬性要求。sanitaryParts 的 basin、showerHead、cistern、bowl 是洗手盆、花洒、水箱、坐便器。一套现代 washroom 的多个零件只算一组，传统 washTub、ewer 表示浴桶与水壶，不含现代设施。mechanisms 按实建零件计，cog 齿轮、dial 表盘、roller 卷筒、flange 挡盘。"
    if context.get("evidence", {}).get("settlement"):
        guide += " Settlement-1 的跨区城墙、门洞、河流、桥梁、郊野均在地形网格内，按 settlement 的实测数据核验，不列入独立建筑。enclosure 是闭合环墙的段数、半径及陆门水门，贯穿河流由 terrain.waterM 验证，moat 是独立的环形水壕，bridges 含两座跨壕门桥（如有水壕）。完整地标清单以 parametric.landmarks 为准，builtEvidence.landmarks 仅抽取专用结构。openAreas 的 bankGapM 是实际地面到指定水域的最短平面间隔，nearBankEdgeM 是十米带内边缘长度，nearBank 只核对临岸，不说明供水或步道通达。rural.common 与 sharedOutdoorCenter 是住宅围合的公共中心，树、井与公共空地在地形内。openCourtCenters 只指单体建筑露天内院。millRaces 给出水轮槽退水渠至真实水域的平面连通及路下段，不能证明动力和水流。landmarkForms 是依序实际建造的各地标或各组的翼楼。"
    if context.get("componentEdit", {}).get("group"):
        guide += " 本次仅审核选中组，selectedCounts 是选中组内授权的各类成员数。outsideRequest 为原话没有要求改动的其他类别及名称样例，例如同一分区内的作坊不是住宅。不得把场景中其他组或全城的数量作为本次验收分母，未授权类别应不变。componentEdit.operations 记录各类成员的授权操作、实际变化数和重新建模数。历史规划及视图不反映本次修改，未变成员可能已符合要求。"
    if context.get("settings", {}).get("generator") == "OpenLand-1":
        guide += " 新纯景观各区的独立步道看 trailLengthM 与 trailCells，maxTrailGrade 为最陡中心段的高差除以水平距离。pools 为湿地浅水池，reedClumps 为芦苇丛。步道与田路证据分开。"
    if context.get("componentEdit", {}).get("group"):
        guide += " 批量饰面修改逐件回读材质槽。operations 的 finishMatched 是最终满足该补丁的数目，含 alreadyMatched 原已符合数，changed 只计发生变更的成员，不得据此认定其余成员漏改。仍需核验补丁含义和目标范围。"
    if (
        "actual" in context.get("componentEdit", {})
        and "changedCells" in context["componentEdit"]
    ):
        guide += " 本次仅按 intent 及实际修改范围审核。componentEdit.actual.unchangedFailures 是修改前后完全相同的旧缺口，不涉及本次要求的仅作建议，不能据此否决局部改动。若本次要求修复该缺口，仍须核验。sampleFinishes 记录实物材质前后值。addedUnits 逐件实测新增物品，优先于初始设计数量和旧 furnitureChecks。windowPostGapM 是同层到最近窗棂的平面距离，不保证视线畅通。"
    if context.get("componentEdit", {}).get("selectedPiece"):
        guide += " selectedPiece 来自修改前已绑定的工作台作品。designLabel 为装配时的部件名称，可能与外层建筑构件同名。按选中路径、原话、装配归属与 actual 实测改动审核。"
    if context.get("componentEdit", {}).get("acceptedAlternative"):
        guide += " 本次增设已由用户在选项和修改预览中确认让步，当前验收以 componentEdit.acceptedAlternative 为准。只按 acceptedCount 和 acceptedKinds 对照 operations 实际增设数量及种类，requestedCount 及 intent 原数量仅为历史目标。仍须核查其他未被放宽的明确要求。"
    if context.get("componentEdit", {}).get("upgrade"):
        guide += " 本次只审核选中实例的重建。原城市规划和视图为历史背景，当前以 componentEdit 为准。sizeM 是原定向包围盒实际尺寸，maxCornerErrorM 为世界坐标八角点最大偏差，容差0.00001米。retained.coreM 是主楼内可用尺寸，外观继承，室内按楼层查看，不要求穿透外墙。新网格已按米建模，实例缩放已相应换算。"
    if context.get("settings", {}).get("generator") == "Urban-1":
        guide += " sections 为设计目标，按实际 landmarkForms 翼楼核验。只在实际配方有 apparatus 时计入对应外露设备，sails 为风帆主轴，paddles 为水轮，hoist 为提升架，count 分别指翼、斗或绳路数。室内仍须独立核验。tiered 是上下两层飞檐，swept 为单层起翘檐，saw 是锯齿天窗，monitor 为凸起采光带。furnace 是带出料拱和烟囱的竖炉，kiln 是有火口和穹顶的圆窑，flue 仅为空烟筒。stage 是敞口舞台，rake 是阶梯观众席，frame 为开敞柱架，stalls 还设有两排陈列柜台。squares 是地形网格内实铺的广场，不列作独立建筑。sitePairs 为共同选址实测。plaza 仅铺地，不能据此推断有活动设施。"
    if context.get("settings", {}).get("generator") == "Urban-1":
        guide += " 两岸比较用实际坐标之差，东坐标较小为西，北坐标较小为南，均相对另一栋；没有水体边界证据时勿凭绝对值推断所在河岸。未限定数量时不能把存在其他连接判为缺失。"
    guide += " 室内分配 missing 含设计师自行补充的可选陈设。核查原话、确认清单与 furnitureChecks、capacityChecks，未被点名或承诺的设备缺额记入建议，不得编造要求。用户已选择的减量、改位置和小尺寸候选按其实际让步核对。"
    guide += (
        ' 仅将违反用户明确要求、确认清单、几何或连接约束的具体问题写入 issues。外观重复、装饰不足、个人偏好、推断出的配套建议等，除非违背明确要求，否则不得判为失败。可选 suggestions 仅列外观改进建议，最多3条，每条不超过200字。没有硬性问题时 pass=true 且 issues=[]。完整回复示例为 {"action":"check","arguments":{"pass":true,"issues":[],"suggestions":[]}}。'
        "示例只用于说明格式，结论依据本次证据。"
    )
    if (context.get("externalPlacement") or {}).get("roomDetails"):
        guide += " externalPlacement.roomDetails 是最新 WIR 中实际保留的分室实物盲察，按路径对应到室内组。分别核对所有原话要求。外部增补未通过不说明原有组内有或没有该功能，须独立查验。不能用名字、计划、叶件数量或失败的替换充数，观察不足仍须报缺。"
    if context.get("roomReview"):
        from .room_studio import LEGEND

        guide += (
            " roomReview 为全部换装和摆放后本次最终实物。actual 使用世界坐标，relative 中 aligned 表示使用面中心朝向另一件，axialGapM 为该轴净距，出口证据不推断门外。按用户原话逐项检查，逐项追溯到用户原句。用户只要求相对关系时，不能额外强加绝对方位。axisReview 是转动前各侧的实物辨识记录，以 actual 转后方向判定当前关系。inventory 只用于核实仍在场的实物细节，旧稿观察和设置不能覆盖现在的位置。"
            + LEGEND
        )
    for attempt in range(3):
        try:
            answer = run.ask("F", "check", guide, context)
            break
        except InvalidReviewReply as exc:
            if attempt == 2:
                raise InvalidReviewReply("F 复核回复格式异常，未登记候选") from exc
            run.log("review_retry", reason=str(exc), attempt=attempt + 2)
            guide += " 上次返回格式无效，请使用完整回复示例中的键名和字段类型。"
    fields(answer, "pass issues" + (" suggestions" if "suggestions" in answer else ""))
    require(
        answer["pass"] is True and answer["issues"] == [],
        "F 复核未通过 " + str(answer["issues"]),
    )
    return answer


class SkillStudy:
    def __init__(self, flow):
        self.flow = flow
        self.run = flow.run
        self.lib = flow.lib
        self.task = None

    def cached(self, p):
        """A stored success is usable only with live evidence and a readable sample."""
        with self.run.timing.measure("resourceMs"), self.lib.lock:
            entry = self.lib.data["skills"].get(SKILL)
            if not entry:
                return None
            require(entry["enabled"], "黄铜环灯技能已停用")
            check_skill(self.lib, entry)
            key = digest(canonical(p))
            receipt = entry["verified"].get(key)
            if receipt:
                check_trial(self.lib, key, receipt)
            return deepcopy(receipt)

    def ensure(self, p):
        check_input("hanging_ring", p)
        run = self.run
        key = digest(canonical(p))
        with self.lib.lock:
            receipt = self.cached(p)
            entry = deepcopy(self.lib.data["skills"].get(SKILL))
        if receipt:
            run.log("skill_hit", ref=SKILL, parameters=p)
            return receipt["id"]
        require(self.flow.builder, "需要通过 Blender 检测才能试做")
        if not entry:
            run.once("新技能")
            with run.timing.measure("resourceMs"):
                found = self.lib.search("黄铜环形吊灯", self.flow.web, shared=True)
            require(
                not found["missing"],
                "缺少可发送的依据 "
                + str(found["missing"])
                + "。请导入并允许引用资料，或开启网页检索",
            )
            refs = {}
            for hit in found["hits"]:
                for feature in hit["features"]:
                    refs.setdefault(feature, hit)
            excerpts = {h["id"]: h["text"] for h in refs.values()}
            run.bind_references(self.lib, self.flow.web, refs.values())
            rules = run.ask(
                "C",
                "draft_skill",
                '使用给定引用编号，逐一确认片段支持该特征。返回 {"tool":"hanging_ring","citations":{"黄铜":"编号","环形":"编号","吊灯":"编号"}}。证据不符则用空字符串。',
                dict(excerpts=excerpts, features={k: h["id"] for k, h in refs.items()}),
            )
            fields(rules, "tool citations")
            check_references(self.lib, refs.values(), self.flow.web)
            require(
                rules["tool"] == "hanging_ring"
                and rules["citations"] == {k: h["id"] for k, h in refs.items()},
                "技能工具或引用无效",
            )
            entry = dict(
                id=SKILL,
                version=1,
                kind="hanging_lamp",
                enabled=True,
                toolVersion="1.0",
                inputs=RANGES,
                rules=rules,
                sources=refs,
                design="黄铜圆管环，三索，径向肋数为构造参数",
                verified={},
            )
        if not self.task:
            self.task = run.delegate(None, "隔离试做", {"sample"}, "trial")
        last = None
        for attempt in range(2):
            run.check()
            with run.slots[0]:
                answer = run.ask(
                    "E",
                    "build",
                    '只返回 {"tool":"hanging_ring","parameters":{...}}，准确复制要求的四个参数，禁止更改或补充。',
                    dict(required=p, previous=last),
                    self.task,
                )
                fields(answer, "tool parameters")
                require(answer["tool"] == "hanging_ring", "非法试做工具")
                params = answer["parameters"]
                check_input("hanging_ring", params)
                require(not last or params != last["parameters"], "拒绝重复失败输入")
                action = uid()
                start = monotonic()
                try:
                    sample, measured = self.flow.builder.build(
                        "hanging_ring", params, run.active
                    )
                    require(params == p, "样件参数不符合本次目标")
                    trial = dict(
                        id=action,
                        at=now(),
                        parameters=params,
                        measurements=measured,
                        asset=sample.id,
                        seconds=round(monotonic() - start, 3),
                    )
                    run.log("trial", **trial)
                    review(
                        run,
                        dict(
                            required=p,
                            trial=trial,
                            rule=entry["design"],
                            citations=entry["rules"]["citations"],
                        ),
                    )
                except ValueError as e:
                    last = dict(id=action, parameters=params, error=str(e))
                    run.log("trial_failed", **last)
                    if attempt:
                        raise
                    run.once("试样修正")
                    continue
                entry["verified"][key] = trial
                with run.lock, self.lib.lock:
                    run.check()
                    check_skill(self.lib, entry)
                    self.lib.record("skills", entry, active=run.active, sample=sample)
                return action
