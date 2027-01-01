"""Local dominant-color labels. No vision model is used."""

from __future__ import annotations

import colorsys
from typing import Any

import numpy as np
from PIL import Image


def estimate_color(image: Image.Image) -> dict[str, Any]:
    thumb = image.convert("RGB").resize((64, 64), Image.Resampling.BOX)
    arr = np.asarray(thumb).astype(np.float32) / 255.0
    flat = arr.reshape(-1, 3)
    hsv = np.array([colorsys.rgb_to_hsv(float(r), float(g), float(b)) for r, g, b in flat], dtype=np.float32)
    hues = hsv[:, 0] * 360.0
    sats = hsv[:, 1]
    vals = hsv[:, 2]

    usable = (sats >= 0.18) & (vals >= 0.12) & (vals <= 0.96)
    if int(usable.sum()) < 24:
        usable = (sats >= 0.08) & (vals >= 0.08)

    mean_sat = float(sats.mean())
    mean_val = float(vals.mean())
    if int(usable.sum()) == 0:
        hue = 0.0
        sat = mean_sat
        val = mean_val
    else:
        weights = sats[usable] * np.clip(vals[usable], 0.15, 1.0)
        radians = np.deg2rad(hues[usable])
        x = float(np.sum(np.cos(radians) * weights))
        y = float(np.sum(np.sin(radians) * weights))
        hue = float(np.rad2deg(np.arctan2(y, x)) % 360.0)
        sat = float(np.average(sats[usable], weights=weights))
        val = float(np.average(vals[usable], weights=weights))

    return {
        "hue": hue,
        "sat": sat,
        "val": val,
        "mean_sat": mean_sat,
        "mean_val": mean_val,
        "chromatic_ratio": float(usable.mean()),
    }


def color_label(color: dict[str, Any]) -> str:
    sat = float(color["sat"])
    val = float(color["val"])
    hue = float(color["hue"])
    chromatic = float(color.get("chromatic_ratio", 1.0))

    if val < 0.18:
        return "dark"
    if sat < 0.14 or chromatic < 0.12:
        return "bright" if val >= 0.72 else "neutral"
    if hue < 15 or hue >= 345:
        return "red"
    if hue < 40:
        return "orange"
    if hue < 70:
        return "gold"
    if hue < 95:
        return "yellow-green"
    if hue < 150:
        return "green"
    if hue < 185:
        return "cyan"
    if hue < 220:
        return "light-blue"
    if hue < 260:
        return "blue" if val >= 0.38 else "deep-blue"
    return "magenta"
