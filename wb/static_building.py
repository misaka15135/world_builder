"""Identify static building instances and measure their oriented envelope in ENU metres."""

import re
from itertools import product

import numpy as np

from .common import require
from .scene import matrix, points, world


def building(obj, generator, text=""):
    kind = obj["kind"].removeprefix("item_").lower()
    if generator == "Urban-1":
        return kind in {"tower", "landmark"}
    label = obj["name"]
    if re.search(
        r"灯塔|水塔|电塔|信号塔|通讯塔|通信塔|输电塔|铁塔|广告塔|冷却塔|发射塔|储罐|储水塔|电线塔|雕塑|纪念碑|路灯|喷泉|楼梯|窗框|栏杆|钟面|模型底座|桥梁|书架|塔吊",
        label,
    ):
        return False
    if re.search(
        r"(?:^|_)(?:comm|radio|power|cell|antenna|telecom|transmission|tank|road|bridge|bench|lamp|tree|light|flag|wall|floor|door|window|roof|stair|sign|fountain|statue|furniture|chair|desk|bus|car|vessel|water|clock)(?:_|$)",
        kind,
    ):
        return False
    return bool(
        re.search(
            r"(?:^|_)(?:building|house|church|bell|tower|keep|castle|palace|hall|library|museum|office|hotel|lab|watchtower|barracks|station|hospital|school|shop|factory|warehouse|apartment|villa|skyscraper|temple|cathedral|theatre|theater|mansion|residence|mall|arena|pavilion)(?:_|$)",
            kind,
        )
        or re.search(
            r"建筑|住宅|民居|公寓|别墅|大厦|楼(?!梯|板|道)|地标塔|高塔|主塔|双子塔|教堂|礼堂|殿堂|宫殿|主堡|城堡|兵营|实验舱|实验室|展馆|剧场|航站楼|客运站|别院|公馆|客舍|书店|旅馆|厂房|工厂|仓库|车站|商场|商店|店铺|商铺|酒店|宾馆|医院|学校|剧院|影院|会所|场馆|图书馆|美术馆|博物馆|展览馆|办公中心|商业中心|科研中心|研究所|寺庙|书院|客栈|[房屋馆堡塔阁殿楼厅宅]$|\b(?:tower|building|house|castle|museum|library|hotel|palace|hall|skyscraper)\b",
            label,
            re.I,
        )
        or (
            generator == "Compose-1"
            and obj["kind"].startswith("item_")
            and re.search(
                r"(?:这|该|选中|本)(?:一?栋|一?座|的)?(?:建筑|大楼|高楼|楼房|房屋|塔楼|楼宇)|this building",
                text,
                re.I,
            )
        )
    )


def protects_interior(text):
    return bool(
        re.search(
            r"(?:不改[动变]?|不要|不需要|不动|保留|保持|无需|禁止修改)(?:原有|现有|原)?(?:内部|室内|内饰|里面)|(?:内部|室内|内饰|里面)(?:保持)?不变|仅外观|只改外观|exterior only|keep (?:the )?interior",
            text,
            re.I,
        )
    )


def wants_interior(text):
    return bool(
        re.search(r"内部|楼层|分室|房间|楼梯|室内|内饰|内装|interior", text, re.I)
        and not protects_interior(text)
    )


def envelope(data, obj, asset):
    transform = world(data)[obj["id"]]
    axes = transform[:3, :3]
    scale = np.linalg.norm(axes, axis=0)
    basis = axes / scale
    require(
        np.allclose(basis.T @ basis, np.eye(3), atol=1e-7, rtol=0)
        and np.allclose(basis[:, 2], [0, 0, 1], atol=1e-7, rtol=0),
        "倾斜或剪切的实例无法按原占地重建，请先校正建筑及父组变换",
    )
    xyz = np.asarray(asset.mesh["positions"]).reshape(-1, 3)
    low, high = xyz.min(axis=0), xyz.max(axis=0)
    corners = points(transform, list(product(*zip(low, high))))
    size = np.round((high - low) * scale, 6).tolist()
    pivot = (low + high) / 2
    pivot[2] = low[2]
    tr = obj["transform"]
    metric = dict(
        tr,
        translationM=points(matrix(tr), pivot).tolist(),
        scale=(np.asarray(tr["scale"]) / scale).tolist(),
    )
    return size, metric, corners


def verify(before, after):
    error = float(np.max(np.linalg.norm(before - after, axis=1)))
    require(error <= 0.00001, "重建前后世界坐标外廓不一致，已停止替换")
    return error
