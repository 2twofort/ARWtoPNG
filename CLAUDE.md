# CLAUDE.md — ARW → PNG Batch Converter (local, LAN-served)

## What this project is
A small tool that converts a day's camera photos from Sony **ARW (RAW)** into
**ProPresenter-ready PNG** files, in batches of ~200+ at a time. It runs entirely
on a **MacBook Neo** (Apple A18 Pro, 8GB unified memory, fanless, macOS) and is
reached from another computer over the **local Wi-Fi network** through a simple
web page. It does **not** run 24/7 — it is needed for ~3 days only.

This replaces public "ARW to PNG" websites, which crashed on large batches
because they convert *inside the browser tab* and hold every file in RAM at once.

## How it's used (operator flow)
1. Photographer hands an SD card to the media team.
2. Media team copies the ARW files onto their PC.
3. They open the converter page (served from the Neo) in a browser, select the
   ARW files, and click Convert.
4. They download the results as a single **ZIP** of PNGs.
5. They load the PNGs into ProPresenter.

## Architecture — the golden rule
**The browser never converts anything.** It only uploads files, triggers the
job, shows progress, and downloads the ZIP. ALL decoding/resizing/encoding
happens in a backend process on the Neo, reading and writing to local disk,
**one file at a time**. This is non-negotiable — it's the entire reason the
previous tools failed.

- Backend: a local web server on the Neo, bound to `0.0.0.0:<port>` so the media
  PC can reach it at `http://<neo-lan-ip>:<port>`.
- Uploads are **streamed to disk**, not buffered in memory.
- Conversion runs server-side, sequentially (see Performance & limits).
- Output PNGs are written to a working folder, then zipped for download.

## Hard requirements (do not deviate)
- **Output format: 8-bit, sRGB, non-interlaced, opaque RGB PNG** (no alpha).
  This is the maximally-compatible flavor. Earlier JPEGs failed to load in
  ProPresenter (likely non-sRGB / progressive / odd ICC profile); the PNG output
  must avoid all of that. Embed an sRGB profile or none — never a foreign one.
- **Downscale to 4K on the long edge: target long edge = 3840px.**
  Only downscale; **never upscale** a smaller image. Use a high-quality filter
  (Lanczos). Source files are ~60MP / "10K"-class and must be shrunk.
- **Respect EXIF orientation** so portrait shots aren't saved sideways.
- **Process one file at a time** off disk. Never load the whole batch into RAM.
- **Source ARW files are READ-ONLY.** Never modify, move, or delete them. They
  are the user's editing masters (see Lightroom note).
- **One bad file must not stop the batch.** Skip it, log it, keep going.

## Conversion pipeline (per file)
1. Read the ARW from disk.
2. Develop the raw: demosaic, camera white balance, output color space = sRGB,
   output depth = 8-bit.
3. Resize so the long edge is 3840px (skip if already ≤ 3840). Lanczos.
4. Save as PNG: RGB, 8-bit, non-interlaced, optimized, sRGB.
5. Release all buffers before starting the next file.

Reference (Python, rawpy + Pillow):
```python
import rawpy, numpy as np
from PIL import Image

def convert(arw_path, out_path, long_edge=3840):
    with rawpy.imread(arw_path) as raw:
        rgb = raw.postprocess(
            use_camera_wb=True,
            output_color=rawpy.ColorSpace.sRGB,
            output_bps=8,            # 8-bit for ProPresenter compatibility
            no_auto_bright=False,
        )
    img = Image.fromarray(rgb)       # rawpy applies orientation by default
    w, h = img.size
    scale = long_edge / max(w, h)
    if scale < 1:                    # downscale only, never upscale
        img = img.resize((round(w*scale), round(h*scale)), Image.LANCZOS)
    img.save(out_path, "PNG", optimize=True)  # 8-bit RGB, non-interlaced
```

## Tech stack
- **Language:** Python 3.
- **Raw decode:** `rawpy` (wraps LibRaw). Chosen over macOS `sips` because LibRaw
  is self-contained and version-independent of Apple's camera-RAW support — more
  reliable for newer/large Sony bodies. `sips` is an acceptable fallback only.
- **Image ops / encode:** Pillow.
- **Web server:** FastAPI + Uvicorn (or Flask). Must support streamed uploads.
- **Zip:** stream the output folder into a ZIP for download.
- Keep dependencies minimal. No cloud SDKs, no database.

## The web UI (keep it dead simple)
- A single page: file picker (multi-select ARW), a **Convert** button, a progress
  indicator (e.g. "37 / 200, 2 skipped"), and a **Download ZIP** button when done.
- No login, no accounts — it's LAN-only and short-lived.
- The page must tolerate a 200-file, ~15GB upload without freezing: show upload
  progress, and do conversion server-side after upload completes.

## Running it (network)
- Bind to `0.0.0.0:<port>` (pick a high port, e.g. 8000).
- Print the Neo's LAN IP and the full URL on startup for the operator.
- Keep the Mac awake while serving (e.g. wrap the server in `caffeinate`).
- macOS firewall must allow the chosen port; document this in the README.
- Both machines must be on the same Wi-Fi. Note for the user: uploading ~15GB of
  ARW over Wi-Fi is the slowest step — prefer 5GHz/wired and patience.

## Performance & limits (this exact machine)
- A18 Pro, **8GB unified memory**, **fanless** (will thermally throttle under
  sustained load — acceptable here; jobs are short and not continuous).
- A developed 60MP frame is ~180MB in RAM; with intermediate buffers, **process
  sequentially** (concurrency 1; at most 2 if proven safe). Never batch into RAM.
- Expect a ~200-file run to take a few minutes of conversion after upload.

## Storage & lifecycle
- Output PNGs and the ZIP go to a dedicated working folder; allow pointing this at
  an **external drive** to spare the small internal SSD.
- This tool is needed for **~3 days only**. After camp, ARW originals (the
  masters) move to Google Drive. Provide an easy way to clear the working folder
  between days.

## Error handling
- Per-file try/except: on failure, log filename + reason to a run log and a
  visible "skipped" count, then continue. Never abort the whole batch.
- Validate that each input is actually an ARW before processing.
- Surface a final summary: converted N, skipped M (with reasons).

## Lightroom / masters note (important)
PNG is an 8-bit, baked rendering — most of the raw's latitude is gone. The user
plans to edit later in Lightroom; **those edits should be done on the ARW
originals**, not these PNGs. Therefore: ARWs = editable masters (keep + back up
to Google Drive); PNGs = disposable projection proxies. Do not design anything
that depends on editing the PNGs. (If the user later requests editable PNGs,
switch `output_bps=16` — but warn that 16-bit PNG may not load in ProPresenter.)

## Non-goals
- No cloud / no remote VPS. Runs only on the Neo.
- No 24/7 service, no auth system, no multi-user features.
- **No in-browser image processing.** Ever.
- No upscaling, no format other than the specified PNG.

## Definition of done / testing
- Convert a handful of real sample ARWs and confirm a resulting PNG **loads in
  ProPresenter** before relying on it.
- Include one deliberately corrupt/non-ARW file in a test batch and confirm the
  run skips it and finishes.
- Confirm portrait-orientation shots come out upright.
- Confirm a full ~200-file run completes on the Neo without running out of memory.
