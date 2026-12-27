"""Resolve a single explicit material finish for selected-object edits."""

import re

from .common import require
from .parametric.kit import COLORS, EDIT_COLORS, FINISH_NAMES

GUIDE = " 指定材质须保持材料种类。finish 中的目标用于用户指定改材质的部件。light_ 与 dark_ 只改变明度。不能通过改用其他材料制造差异。"

_TERMS = {v: k for k, v in FINISH_NAMES.items() if len(v) > 1}
_TERMS.update({"黑檀木": "ebony", "黑胡桃木": "walnut", "黑大理石": "black_marble"})
_NAMED = re.compile(
    r"(深色|浅色|深|浅)?(" + "|".join(sorted(_TERMS, key=len, reverse=True)) + ")"
)


def named_finish(name):
    """Accept a single material adjective in a confirmed furniture name."""
    if re.search(
        r"带|配|含|把手|面板|台面|镶|包边|拼|嵌|饰条|灯罩|桌腿|椅腿|靠背|不含|不用|不要|仿",
        name,
    ):
        return None
    matches = list(_NAMED.finditer(name))
    if len(matches) != 1:
        return None
    tone, word = matches[0].groups()
    return (("dark_" if tone.startswith("深") else "light_") if tone else "") + _TERMS[
        word
    ]


class AlreadyApplied(Exception):
    """The requested finish is already present on the measured selection."""


def unchanged(text, colors):
    target = requested(text)
    if target and set(colors) == {target}:
        raise AlreadyApplied(f"所选部位已使用{label(target)}，未生成新候选。")


def label(key):
    key = key.removeprefix("boards_")
    prefix, _, tone = key.partition("_")
    if prefix in ("light", "dark") and tone in FINISH_NAMES:
        return ("浅色" if prefix == "light" else "深色") + FINISH_NAMES[tone]
    return FINISH_NAMES.get(key, key)


def retained(value, changed):
    """Read actual bound colors, including instance-local mesh overrides."""
    ids = set(changed)
    keys = set()
    for obj in value.data["objects"]:
        if obj["id"] in ids and not obj["geometry"].get("external"):
            keys.update(obj["materialSlots"])
            keys.update(obj["geometry"].get("partColors", {}).values())
    result = {}
    for m in value.data["materials"]:
        key = m["id"]
        if key not in keys or key == label(key):
            continue
        rgb = [
            round(
                255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055)
            )
            for v in m["baseColor"][:3]
        ]
        result[key] = dict(name=label(key), sRGB="#" + bytes(rgb).hex())
    return result


def contrasting(col):
    red, green, blue = bytes.fromhex(COLORS[col])
    lightness = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    return ("dark_" if lightness >= 123 else "light_") + col


def requested(text):
    # Ambiguous, conditional and multiple assignments still go to the planner.
    found = set()
    for phrase in re.split(r"[，。；,;！!\n]", text):
        if re.search(
            r"不要|不能|不改|不换|不使用|不用|禁用|保持|保留|禁止|除外|不变|别改|avoid|keep|not\b",
            phrase,
            re.I,
        ):
            continue
        for key, label in FINISH_NAMES.items():
            aliases = re.escape(label) + (
                "|黑檀木"
                if key == "ebony"
                else "|黑胡桃木"
                if key == "walnut"
                else "|黑大理石"
                if key == "black_marble"
                else ""
            )
            # Require the material to be the object of an affirmative change verb.
            hit = re.search(
                r"(?:换成|改成|改用|换用|改为|变成|使用|采用|换为|刷成|漆成|涂成|设为|变为|用|\bto\s+|\buse\s+)(?P<shade>深色|浅色|深|浅|light\s+|dark\s+)?(?:的)?(?:"
                + aliases
                + r"|\b"
                + key
                + r"\b)(?=$|的|材质|饰面|色|面板|纹理|质感|板|制|，|。|\s)",
                phrase,
                re.I,
            )
            if hit:
                tone = (hit["shade"] or "").strip().lower()
                found.add(
                    (
                        "dark_"
                        if tone in ("深", "深色", "dark")
                        else "light_"
                        if tone
                        else ""
                    )
                    + key
                )
    return next(iter(found)) if len(found) == 1 else None


def context(text, current=()):
    target = requested(text)
    return dict(
        colors=list(COLORS)
        + sorted((set(current) | {target}) & (EDIT_COLORS - set(COLORS))),
        finish=dict(target=target, materials=FINISH_NAMES),
    )


def check(text, applied):
    target = requested(text)
    if target and applied:
        require(
            target in applied,
            "用户指定的材质为 " + target + "，请按原材料和深浅重新选择，不能替换材料",
        )
