"""GameMap-1. Original outdoor scenes in right-handed WIR-C2 ENU metres."""

import re

VERSION = "GameMap-1"


def eligible(text):
    """Do not redirect single assets, indoor levels or pictures of maps."""
    primary = bool(
        re.search(
            r"游戏(?:场景)?地图|游戏(?:世界|关卡|街区|城区|城镇|城市|地形|大地图)|开放世界|可(?:驾驶|驾车|骑马|探索)的?(?:地图|城市|山谷|街区)|\b(?:(?:game|playable)\s+(?:level|world|map|city|district)|open[ -]?world(?:\s+(?:map|city|game))?)\b|(?:gta|赛博朋克|荒野大镖客).{0,8}(?:大地图|地图)",
            text,
            re.I,
        )
    )
    if not primary:
        # Natural map-scale briefs can name an itinerary without using the
        # game's technical vocabulary. Preserve explicit indoor, infrastructure
        # and small-site requests for their more specialised planners.
        from .program import settlement

        primary = settlement(text)
    return primary and not re.search(
        r"(?i)\b(?:board game|dungeon|indoor|map poster)\b|(?:桌上|墙上|挂|张纸质|一幅|绘制|海报|展示柜里|桌游|桌面).{0,6}(?:游戏地图|开放世界)|(?:不要|无需|不做|不需要)(?:游戏地图|开放世界)|(?:室内|房间|地下城|迷宫)(?:游戏)?(?:地图|关卡)|(?:游戏地图|开放世界).{0,30}(?:建筑内部|能进入楼内|室内分层|室内关卡)|(?:游戏地图|开放世界)(?:中|里面?|上的?)(?:的)?(?:一座|一栋|一件|一间|一个|一辆|一把)|(?:游戏地图|开放世界).{0,15}(?:海报|沙盘|缩略图)",
        text,
    )
