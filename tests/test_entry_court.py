"""EntryCourt-1. Test all cardinal poses and cold WIR revalidation."""

from math import pi

import pytest

from wb.common import Invalid
from wb.composition import entry_court
from wb.parametric.kit import Mesh, World


@pytest.mark.parametrize("yaw", [0, pi / 2, pi, -pi / 2])
@pytest.mark.parametrize("wing", ["porch", "bay", "pergola", "none"])
def test_main_entrance(yaw, wing):
    row = dict(
        wing=wing, gate="picket", setbackM=3.6, hand="left", color="oak", quote="前院"
    )
    site = dict(size=[14, 10, 9], fixedSite=True)
    specs = dict(home=dict(size=[12, 9, 8]))
    poses = dict(home=[[6, 5, 0, yaw]])
    assert entry_court.fit(row, "前院", site, specs, poses) is None
    site["fixedSite"] = False
    with pytest.raises(Invalid, match="原话"):
        entry_court.fit(row, "凉亭", site, specs, poses)
    court, fitted, loc = entry_court.fit(row, "前院", site, specs, poses)
    w = World("庭院", fitted["size"], "sample")
    w.namespace = "compose"
    w.group("site", "场地")
    entry_court.add(w, court)
    m = Mesh()
    m.box("stone", [0, 0, 4], [12, 9, 8])
    w.define("home", m)
    w.put("home", loc["home"][0][:3], "site", yaw=yaw, kind="item_home")
    scene = w.scene()
    assert entry_court.verify(scene, court)["meshMatched"]
    for obj in scene.data["objects"]:
        if obj["kind"] == "item_home":
            obj["transform"]["translationM"][1] += 0.03
            assert not entry_court.verify(scene, court)["meshMatched"]
            break
