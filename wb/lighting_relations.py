"""LightingRelations-1. Same-camera display code values, pixels, no quality ranking."""

import numpy as np

from .lighting_surface import luma

VERSION = "LightingRelations-1"
SURROUND = "@surround"


def readings(y, mask, before=None):
    """Count shadow/highlight transitions at corresponding pixels, including offsetting losses."""
    values = y[mask]
    row = dict(px=int(values.size))
    if values.size < 12:
        return row
    low, high = values <= 24, values >= 231
    row.update(
        y10_50_90=np.round(np.percentile(values, [10, 50, 90]), 2).tolist(),
        darkPx=int(low.sum()),
        brightPx=int(high.sum()),
        blackPx=int((values <= 1).sum()),
        whitePx=int((values >= 254).sum()),
    )
    # Contrast inside the region only. Never count the edge against the window or sky.
    gaps = []
    for data, area in ((y, mask), (y.T, mask.T)):
        valid = area[:-1] & area[1:]
        gaps.append(np.abs(data[:-1][valid] - data[1:][valid]))
    steps = np.concatenate(gaps)
    if steps.size >= 12:
        row["step90"] = round(float(np.percentile(steps, 90)), 2)
    if before is not None:
        prior = before[mask]
        row.update(
            newDarkPx=int((low & (prior > 24)).sum()),
            leftDarkPx=int((~low & (prior <= 24)).sum()),
            newBrightPx=int((high & (prior < 231)).sum()),
            leftBrightPx=int((~high & (prior >= 231)).sum()),
            over5Px=int((np.abs(values - prior) > 5).sum()),
        )
    return row


def report(rgb, masks, watch, focus=None, original=None, *, upper=None):
    y = luma(rgb)
    before = luma(original) if original is not None else None
    areas = {"@frame": np.ones_like(y, dtype=bool)}
    for key in watch:
        areas[key] = masks[key][0]
        if key + "#opening" in masks:
            areas[key + "#opening"] = masks[key + "#opening"][0]
    if focus:
        areas["@focus"], areas[SURROUND] = masks[focus]
        if upper is not None:
            areas["@upper"] = upper[1]
        group = focus.rpartition("/")[0]
        siblings = areas["@siblings"] = np.zeros_like(y, dtype=bool)
        for key, pair in masks.items():
            if key != focus and key.rpartition("/")[0] == group:
                siblings |= pair[0]
    result = {k: readings(y, v, before) for k, v in areas.items()}
    if "@upper" in result:
        result["@upper"]["zM"] = upper[0]
    if focus:
        value = result["@focus"]["y10_50_90"][1]
        for key, row in result.items():
            if key != "@focus" and "y10_50_90" in row:
                row["focusGap"] = round(value - row["y10_50_90"][1], 2)
    return result
