"""Controlled multilingual terms. Never forward source names or free-form descriptions."""

import re
import unicodedata
from urllib.parse import urlsplit

# Only terms from the application vocabulary can reach agent context.
CATEGORIES = {
    "茶具餐厨": "kitchen kitchenware tableware",
    "装饰器皿": "decor decorative",
    "座椅": "seating seat",
    "灯具": "lighting lamp",
    "食物": "food",
    "桌台": "table tables",
    "绿植": "plant plants greenery",
    "收纳用品": "storage",
    "收纳家具": "shelving",
    "餐饮设施": "catering",
    "餐饮": "culinary",
    "容器收纳": "containers",
    "电器仪器": "instruments electronics",
    "装饰陈设": "ornaments furnishings",
    "陈列用品": "display props",
    "公共设施": "infrastructure utilities",
    "随身用品": "personal accessories",
    "文体休闲": "leisure sports",
    "家具": "furniture",
    "床具": "bed beds bedding",
    "建筑构件": "architecture architectural",
    "门窗": "doors windows",
    "装饰艺术": "art",
    "电子设备": "electronic",
    "家用电器": "appliances appliance",
    "办公文具": "office stationery",
    "工具设备": "tools equipment",
    "工业设施": "industrial",
    "服饰配件": "apparel",
    "休闲娱乐": "recreation",
    "交通运输": "transport vehicles",
    "自然环境": "nature",
    "岩石": "rocks boulders",
    "树木": "trees",
    "枯木": "logs branches",
    "其他": "other",
}
ALIASES = {
    "建筑": "建筑构件",
    "建筑部件": "建筑构件",
    "装饰": "装饰艺术",
    "装饰品": "装饰艺术",
    "家电": "家用电器",
    "电器": "家用电器",
    "电子电器": "电子设备",
    "电子产品": "电子设备",
    "办公": "办公文具",
    "文具": "办公文具",
    "办公用品": "办公文具",
    "工具": "工具设备",
    "工业": "工业设施",
    "服饰": "服饰配件",
    "个人用品": "服饰配件",
    "运动娱乐": "休闲娱乐",
    "休闲": "休闲娱乐",
    "交通工具": "交通运输",
    "交通": "交通运输",
    "自然": "自然环境",
    "岩石石材": "岩石",
    "石头": "岩石",
    "植物": "绿植",
    "树木植被": "树木",
    "木材": "枯木",
    "厨具": "茶具餐厨",
    "餐厨": "茶具餐厨",
    "容器": "收纳用品",
    "收纳容器": "收纳用品",
    "收纳": "收纳用品",
    "桌子": "桌台",
    "椅子": "座椅",
    "decor & art": "装饰陈设",
    "tools & equipment": "工具设备",
    "vehicles & transport": "交通运输",
    "apparel & personal items": "随身用品",
    "industrial & infrastructure": "公共设施",
    "electronics & appliances": "电器仪器",
    "containers & storage": "容器收纳",
    "office & stationery": "办公文具",
    "food & kitchen": "餐饮",
}
VOCABULARY = """
风格化 stylized stylised
写实 逼真 realistic photorealistic
低多边形 低模 lowpoly
纯色材质 纯色 solid
浴室 卫生间 bathroom
水槽 洗手盆 水池 sink basin
马桶 坐便器 toilet
浴缸 bathtub bath
淋浴 shower
客厅 livingroom
卧室 bedroom
厨房 kitchen
冰箱 refrigerator fridge
烤箱 oven
洗衣机 washer
地毯 rug carpet
窗帘 curtain
枕头 pillow
显示器 屏幕 monitor screen
键盘 keyboard
鼠标 mouse
金属 metal
木质 木制 木头 木材 原木 wood wooden timber
陶瓷 ceramic
玻璃 glass
皮革 leather
石材 marble stone
木凳 woodenstool
木桌 woodentable
木椅 woodenchair
餐椅 diningchair
餐桌 diningtable
茶几 茶桌 coffeetable
桌子 桌 table tables
书桌 写字台 办公桌 desk
椅子 椅 chair chairs
长椅 长凳 bench
阅读 reading
休闲椅 lounge
扶手椅 armchair
高脚凳 barstool
边桌 边几 sidetable
圆形 round
用餐 dining
水果 fruit
苹果 apple
青柠 lime
甜点 dessert
蛋糕 cake
胡萝卜 carrot
草莓 strawberry
巧克力 chocolate
面包 bread
可颂 羊角包 croissant
烘焙 bakery
咖啡 coffee
餐车 推车 cart
饮品 beverage
盆栽 potted
编织 wicker
篮子 basket
置物架 shelves
书架 bookshelf
砧板 切菜板 chopping
盘子 餐盘 plate
容器 container
装饰 decorative
灯 lamp
顶灯 ceiling
花瓶 vase vases
茶壶 teapot
茶杯 cup
茶具 tea
凳子 凳 stool stools
折叠 folding
复古 vintage antique
水壶 kettle
水罐 jug
碗 bowl
台灯 工作灯 desklamp
油灯 oil
管道 pipe
工业风 industrial
家具 furniture
餐具 dishes
照明 light
现代 modern
户外 outdoor
床 bed beds
沙发 sofa sofas couch couches
柜子 橱柜 cabinet cupboard cabinets cupboards
抽屉 drawer drawers dresser
搁架 货架 shelf shelving
吊灯 chandelier pendant chandeliers
壁灯 sconce sconces
手电筒 flashlight torch
落地灯 floorlamp
瓶子 瓶 bottle bottles
铁罐 罐头 can cans tin
桶 木桶 barrel barrels drum
水桶 bucket
木箱 crate crates
盒子 箱子 box boxes
锅 平底锅 pot pots pan pans
勺子 spoon
叉子 fork
刀具 刀 knife knives
蔬菜 vegetable vegetables
饮料 drink drinks
雕塑 雕像 sculpture statue figurine
相框 画框 frame frames
钟表 时钟 clock clocks
收音机 radio
相机 摄影机 camera
电脑 计算机 computer
电话 手机 phone telephone
音箱 扬声器 speaker
炉子 炉灶 stove heater
书 书籍 书本 book books
百科全书 百科辞典 encyclopedia encyclopaedia
图书馆 藏书室 library
套装 成套 set
展示牌 标牌 告示牌 signage
写字板 书写板 writingboard
粉笔 chalk
立式 落地式 standing
笔 铅笔 pen pencil
包 背包 bag backpack
帽子 hat
鞋 鞋子 shoe shoes
运动 体育 sport sports
球 ball
玩具 toy toys
游戏 game games
乐器 instrument instruments
车 汽车 car vehicle
自行车 bicycle bike
船 帆船 boat ship sailing
扳手 wrench spanner wrenches
锤子 榔头 hammer mallet
螺丝刀 改锥 screwdriver
锯子 手锯 saw
斧头 斧 axe hatchet
扫帚 扫把 broom
梯子 ladder
工具 tool tools
设备 equipment
园艺 garden gardening
消防栓 消火栓 hydrant
窗 窗户 window windows
门 大门 door gate doors
栅栏 围栏 fence barrier
树 树木 tree trees
树桩 树根 stump root roots
原木段 树干 log logs
树枝 branch branches
树苗 sapling
灌木 灌木丛 shrub bush shrubs bushes
草 草丛 grass
苔藓 moss
花 花卉 野花 flower flowers wildflower
多肉 succulent cactus
岩石 石块 石头 rock rocks boulder boulders
悬崖 峭壁 cliff
海岸 coastal
沙漠 desert
动物 animal wildlife
布艺 布料 fabric textile
塑料 plastic
黄铜 brass
钢 steel
铁 iron
混凝土 水泥 concrete
红色 red
蓝色 blue
绿色 green
黑色 black
白色 white
床头柜 nightstand
坐垫 抱枕 pillow cushion
屏风 divider
镜子 镜 mirror
灯泡 bulb
灯笼 提灯 lantern
路灯 streetlight
风扇 吊扇 fan
黑板 chalkboard blackboard
卡车 truck
轮胎 tire tyre
轮椅 wheelchair
箱包 手提箱 suitcase luggage
腕表 怀表 手表 watch
眼镜 glasses spectacles
雨靴 靴子 boots
手套 gloves
望远镜 telescope binoculars
显微镜 microscope
放大镜 magnifier
电视 电视机 tv television
微波炉 microwave
电缆 cable
电钻 钻机 drill
钳子 钢丝钳 pliers
卷尺 tape
发电机 generator
泵 pump
灭火器 extinguisher
交通 道路 traffic road
垃圾桶 trash bin
足球 soccer football
棒球 baseball
国际象棋 chess
松树 pine
冷杉 fir
蕨类 fern
花盆 planter flowerpot
洋葱 onion
柠檬 lemon
香蕉 banana
葡萄酒 wine
大理石 marble
中式 chinese
哥特式 哥特 gothic
老式 旧 old
香烟 烟盒 cigarette
救生衣 lifejacket
罗盘 指南针 compass
立面 facade
楼梯 stairs staircase
堡垒 fort
收银机 register
扩音器 megaphone
音响 boombox
燃烧器 喷灯 本生灯 burner
磁带机 随身听 cassette
化学 实验器皿 chemistry
电路板 circuit
投影仪 放映机 投影幕 projector
牛油果 鳄梨 avocado
生姜 ginger
猕猴桃 奇异果 kiwi
荔枝 lychee
梨 pear pears
石榴 pomegranate
食品 食物 food
保温瓶 保温壶 thermos
红薯 potato
标志 警示牌 sign
空调 aircon
警报器 火警器 alarm
风管 airduct duct
电线杆 poles
起重机 吊车 crane
井盖 manhole
尤克里里 ukulele
飞镖靶 dartboard
棋盘 chessboard sungka
泛光灯 floodlight
荧光灯 fluorescent
探照灯 searchlight
植物 绿植 plant plants botany
树皮 bark
竹芋 calathea
白屈菜 celandine
冰叶日中花 iceplant
蒲公英 dandelion
树叶 干叶 leaf leaves
山坡 mountainside
荨麻 nettle
发财树 pachira
长春花 periwinkle
老鼠 rat
杂草 weed
笔记本 活页本 notebook
写字夹板 clipboard
便签本 notepad notepads
明信片 postcard
文具 stationery
开放式 敞开 敞开式 开放 open
封闭式 封闭 closed
分格 格架 cubbies
层板 层架 分层 tiers
格栅 slatted
柜门 doorset
双门 doubledoors
拉手 把手 pulls handles
软包 软垫 upholstered padded
高背 highback
低背 lowback
扶手 armrests
无扶手 armless
靠背 backrest
双人 双座 loveseat
转椅 swivel
脚轮 滚轮 casters
靠垫 backcushion
方形 正方形 square
长方形 矩形 rectangular
椭圆 oval
平顶 平面台面 flattop
横撑 crossbar
雕花 雕刻 carved
做旧 磨损 distressed weathered
漆面 painted
浅木色 lightwood
深木色 darkwood
木纹 woodgrain
矮柜 低柜 lowboard
边柜 餐边柜 sideboard
斗柜 抽屉柜 chestofdrawers
书柜 bookcase
金属框 钢架 metalframe
床架 bedframe
床头板 床头 headboard
旋钮 knobs
表盘 dial
吊挂 hanging
底座 pedestal
单人 single
长桌 longtable
台钻 drillpress
检修 工坊 workshop
敞腿空间 膝部空间 kneeopening
电影银幕 电影宽银幕 影院银幕 放映银幕 moviescreen cinemascreen projectionscreen
影厅排椅 剧场排椅 影院座椅 cinemaseat theaterseat theatreseat auditoriumseat
台球桌 桌球台 撞球桌 斯诺克球桌 billiardtable billiardstable pooltable snookertable
商品货架 超市货架 商品架 商超货架 retailshelf retailshelving gondolashelving
成衣挂架 服装衣架 服装架 挂衣架 garmentrack clothingrack clothesrail
精品展台 商品展台 陈列台 displaystand displayplinth
餐饮档口 配餐台 自助餐台 foodcounter buffetcounter
餐饮卡座 餐厅卡座 diningbooth restaurantbooth
售票窗 售票亭 ticketbooth
玻璃展柜 博物馆展柜 displaycase showcase
仓储货架 仓库货架 storagerack warehouserack
演出舞台 剧场舞台 proscenium theaterstage
候车长椅 候诊长椅 waitingbench
诊疗床 检查床 exambed examinationtable
接待台 前台 receptiondesk
收银台 checkoutcounter
储物柜 更衣柜 locker lockers
双面 doublesided
带货 满载 stocked
悬挂服装 挂满衣物 hangingclothes
提包 手袋 handbag handbags
展品 exhibitedartifact
分餐盘 分餐盆 servingtrays
货箱 货盒 cartons crates
咖啡吧台 咖啡柜台 coffeebar coffeecounter
实验台 实验桌 labbench laboratorybench
工作台 工作桌 workbench
会议桌 conferencetable meetingtable
阅览桌 阅读桌 readingtable
健身器材 健身器械 gymmachine fitnessequipment
""".strip().splitlines()


def terms(text):
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return re.findall(r"[a-z0-9]+|[一-鿿]+", text.casefold())


def category_key(name):
    name = name.strip().casefold()
    if name in CATEGORIES:
        return name
    for key, aliases in CATEGORIES.items():
        if name in aliases.split() or name == aliases:
            return key
    return ALIASES.get(name)


def _labels(words, category):
    tokens = set(terms(words))
    tokens.update(word for word in COMPOUNDS if word in words)
    for word, parts in {
        "木凳": "木质 凳子",
        "木桌": "木质 桌子",
        "木椅": "木质 椅子",
        "餐桌": "用餐 桌子",
        "餐椅": "用餐 椅子",
        "茶几": "桌子",
        "边桌": "桌子",
        "扶手椅": "椅子",
        "高脚凳": "凳子",
    }.items():
        if word in tokens:
            tokens.update(parts.split())
    tokens.update(
        phrase.replace(" ", "")
        for phrase in (
            "coffee table",
            "side table",
            "desk lamp",
            "floor lamp",
            "low poly",
            "living room",
        )
        if phrase in words
    )
    padded = " " + words + " "
    tokens.update(
        phrase.replace(" ", "")
        for phrase in (
            "movie screen",
            "cinema screen",
            "projection screen",
            "theater seat",
            "theatre seat",
            "cinema seat",
            "auditorium seat",
            "pool table",
            "snooker table",
            "billiard table",
            "billiards table",
            "retail shelf",
            "retail shelving",
            "gondola shelving",
            "garment rack",
            "clothing rack",
            "clothes rail",
            "display stand",
            "display plinth",
            "food counter",
            "buffet counter",
            "dining booth",
            "restaurant booth",
            "ticket booth",
            "display case",
            "storage rack",
            "warehouse rack",
            "theater stage",
            "waiting bench",
            "exam bed",
            "examination table",
            "reception desk",
            "checkout counter",
            "double sided",
            "hanging clothes",
            "exhibited artifact",
            "serving trays",
            "coffee bar",
            "coffee counter",
            "lab bench",
            "laboratory bench",
            "conference table",
            "meeting table",
            "reading table",
            "fitness equipment",
            "gym machine",
        )
        if " " + phrase + " " in padded or " " + phrase + "s " in padded
    )
    groups = [g for g in VOCABULARY if tokens.intersection(g.split())]
    category = category_key(category) or "其他"
    groups.insert(0, category + " " + CATEGORIES[category])
    return groups


COMPOUNDS = {
    word
    for group in VOCABULARY
    for word in group.split()
    if len(word) > 1 and not word.isascii()
}


def provider(meta):
    """Classify the declared HTTPS source, without asserting copyright ownership."""
    url = urlsplit(meta["source"])
    if url.hostname == "polyhaven.com" and url.path == "/a/" + meta["id"]:
        return "polyhaven"
    if url.hostname == "kenney.nl" and url.path.startswith("/assets/"):
        return "kenney"
    return "other"


def _index(meta):
    values = (
        [meta[k] for k in ("category", "name", "id")]
        + meta["tags"]
        + [meta.get("titleZh", "")]
    )
    words = " ".join(terms(" ".join(values)))
    groups = _labels(words, meta["category"].casefold())
    return dict(
        provider=provider(meta),
        text=words + " " + " ".join(groups),
        labels=groups,
        category=meta["category"].casefold(),
    )
