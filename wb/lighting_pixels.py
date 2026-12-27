"""LightingTrial-1. Read the diagnostic PNG in Blender, without a second transform."""

from pathlib import Path

if __name__ == "__main__":
    import bpy
    import numpy as np

    image = bpy.data.images.load(str(Path("probe.png").resolve()))
    image.colorspace_settings.name = "Non-Color"
    width, height = image.size
    rgba = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(rgba)
    rgb = rgba.reshape(height, width, 4)[::-1, :, :3]
    Path("probe.rgb").write_bytes(np.rint(rgb * 255).astype(np.uint8).tobytes())
