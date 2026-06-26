"""
ARW -> PNG conversion pipeline.

ONE file at a time, off disk. Never loads a whole batch into RAM.
Output: 8-bit, sRGB, non-interlaced, opaque RGB PNG (no alpha).
Downscale long edge to 3840px (never upscale). Respect EXIF orientation.

This module has no web/server code on purpose, so it can be tested alone:
    .venv/bin/python convert.py some_photo.ARW out.png
"""

from __future__ import annotations

import os

# Sony raw extensions we accept. ARW is the main one; the others are close kin
# from the same family and decode through the same LibRaw path.
ARW_EXTENSIONS = {".arw", ".arq", ".sr2", ".srf"}

LONG_EDGE = 3840  # 4K on the long edge


def is_arw_filename(name: str) -> bool:
    """Cheap pre-check by extension before we bother opening the file."""
    return os.path.splitext(name)[1].lower() in ARW_EXTENSIONS


def convert_one(arw_path: str, out_path: str, long_edge: int = LONG_EDGE) -> None:
    """
    Convert a single ARW file to a ProPresenter-ready PNG.

    Raises on failure so the caller can log + skip that one file. The source
    ARW is opened read-only and never modified.
    """
    # Imported here (not at module top) so importing this module stays cheap and
    # so a missing dependency produces a clear error only when actually used.
    import rawpy
    import numpy as np  # noqa: F401  (rawpy returns numpy arrays)
    from PIL import Image

    with rawpy.imread(arw_path) as raw:
        rgb = raw.postprocess(
            use_camera_wb=True,                  # camera's own white balance
            output_color=rawpy.ColorSpace.sRGB,  # bake to sRGB
            output_bps=8,                         # 8-bit for ProPresenter
            no_auto_bright=False,
            # rawpy applies EXIF orientation by default, so portraits stay upright.
        )

    img = Image.fromarray(rgb)

    # Drop any alpha channel -> opaque RGB only.
    if img.mode != "RGB":
        img = img.convert("RGB")

    # Downscale only; never upscale a smaller image.
    w, h = img.size
    scale = long_edge / max(w, h)
    if scale < 1:
        img = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS)

    # Save: RGB 8-bit, non-interlaced, optimized.
    # The pixels are already sRGB (rawpy baked them) and we built the image from
    # a raw array, so there is NO embedded ICC profile at all -- that satisfies
    # "embed an sRGB profile or none, never a foreign one" with the safest, most
    # compatible option (none). A foreign/odd profile is what broke the old
    # JPEGs in ProPresenter. Pillow writes baseline (non-interlaced) PNG here.
    img.save(out_path, format="PNG", optimize=True)

    # Help the GC let go of the big buffers before the next file.
    img.close()
    del rgb, img


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 3:
        print("usage: python convert.py INPUT.ARW OUTPUT.PNG")
        raise SystemExit(2)

    src, dst = sys.argv[1], sys.argv[2]
    convert_one(src, dst)
    size = os.path.getsize(dst)
    print(f"OK -> {dst} ({size/1_000_000:.1f} MB)")
