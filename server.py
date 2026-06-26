"""
ARW -> PNG batch converter -- local LAN web server.

The browser ONLY uploads files, starts the job, polls progress, and downloads a
ZIP. ALL image work happens here on the Mac, one file at a time, off disk.

Run it with the start.command launcher (recommended) or directly:
    .venv/bin/python server.py

Optional environment variables:
    ARW2PNG_PORT     port to listen on            (default 8000)
    ARW2PNG_WORKDIR  working folder for files     (default ./work)
                     point this at an external drive to spare the internal SSD
"""

from __future__ import annotations

import io
import os
import shutil
import socket
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Request
from fastapi.responses import JSONResponse, StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from convert import convert_one, is_arw_filename

# ---------------------------------------------------------------------------
# Paths / config
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
PORT = int(os.environ.get("ARW2PNG_PORT", "8000"))
WORKDIR = Path(os.environ.get("ARW2PNG_WORKDIR", BASE_DIR / "work")).resolve()
UPLOAD_DIR = WORKDIR / "uploads"
OUTPUT_DIR = WORKDIR / "output"
ZIP_PATH = WORKDIR / "converted_pngs.zip"
LOG_PATH = WORKDIR / "run.log"

UPLOAD_CHUNK = 1024 * 1024  # 1 MiB: stream uploads to disk, never buffer whole files


def ensure_dirs() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


ensure_dirs()

# ---------------------------------------------------------------------------
# Job state (single job at a time -- this is a one-user LAN tool)
# ---------------------------------------------------------------------------
_lock = threading.Lock()
job = {
    "phase": "idle",     # idle | converting | done | error
    "total": 0,
    "done": 0,
    "skipped": 0,
    "current": "",
    "errors": [],         # list of "filename: reason"
    "started": None,
    "finished": None,
    "zip_ready": False,
}


def log(msg: str) -> None:
    line = f"{datetime.now().isoformat(timespec='seconds')}  {msg}"
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


# ---------------------------------------------------------------------------
# The conversion worker (runs in a background thread, sequential, one-at-a-time)
# ---------------------------------------------------------------------------
def run_conversion() -> None:
    files = sorted(p for p in UPLOAD_DIR.iterdir() if p.is_file())
    with _lock:
        job.update(
            phase="converting", total=len(files), done=0, skipped=0,
            current="", errors=[], finished=None, zip_ready=False,
            started=time.time(),
        )
    log(f"Conversion started: {len(files)} file(s)")

    for path in files:
        with _lock:
            job["current"] = path.name

        # Validate it is actually an ARW before processing.
        if not is_arw_filename(path.name):
            with _lock:
                job["skipped"] += 1
                job["errors"].append(f"{path.name}: not an ARW file (skipped)")
            log(f"SKIP {path.name}: not an ARW file")
            continue

        out_path = OUTPUT_DIR / (path.stem + ".png")
        try:
            convert_one(str(path), str(out_path))
            with _lock:
                job["done"] += 1
            log(f"OK   {path.name} -> {out_path.name}")
        except Exception as exc:  # one bad file must NOT stop the batch
            # Don't leave a half-written PNG behind.
            try:
                if out_path.exists():
                    out_path.unlink()
            except OSError:
                pass
            with _lock:
                job["skipped"] += 1
                job["errors"].append(f"{path.name}: {exc}")
            log(f"SKIP {path.name}: {exc}")

    # Build the ZIP of all output PNGs.
    with _lock:
        job["current"] = "(zipping results...)"
    try:
        make_zip()
        with _lock:
            job["zip_ready"] = True
    except Exception as exc:
        with _lock:
            job["errors"].append(f"ZIP build failed: {exc}")
        log(f"ZIP build failed: {exc}")

    with _lock:
        job["phase"] = "done"
        job["current"] = ""
        job["finished"] = time.time()
    log(
        f"Conversion finished: converted {job['done']}, "
        f"skipped {job['skipped']}"
    )


def make_zip() -> None:
    pngs = sorted(OUTPUT_DIR.glob("*.png"))
    # Write to a temp name then move into place, so a download never grabs a
    # half-written zip.
    tmp = ZIP_PATH.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_STORED) as zf:
        # PNGs are already compressed; ZIP_STORED avoids wasting CPU/heat
        # re-compressing them on this fanless machine.
        for p in pngs:
            zf.write(p, arcname=p.name)
    tmp.replace(ZIP_PATH)
    log(f"ZIP ready: {ZIP_PATH.name} ({len(pngs)} PNG(s))")


# ---------------------------------------------------------------------------
# Web app
# ---------------------------------------------------------------------------
app = FastAPI(title="ARW -> PNG Converter")


@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    """
    Receive ONE file and stream it straight to disk in chunks. The browser
    calls this once per selected file so it can show per-file upload progress
    and we never hold a whole file (let alone the batch) in RAM.
    """
    ensure_dirs()
    # Use only the base name -- ignore any path the browser might send.
    safe_name = os.path.basename(file.filename or "unnamed")
    dest = UPLOAD_DIR / safe_name
    with open(dest, "wb") as out:
        while True:
            chunk = await file.read(UPLOAD_CHUNK)
            if not chunk:
                break
            out.write(chunk)
    await file.close()
    return {"ok": True, "saved": safe_name}


@app.post("/convert")
async def start_convert():
    """Kick off the conversion job in a background thread."""
    with _lock:
        if job["phase"] == "converting":
            return JSONResponse(
                {"ok": False, "error": "A conversion is already running."},
                status_code=409,
            )
    t = threading.Thread(target=run_conversion, daemon=True)
    t.start()
    return {"ok": True}


@app.get("/progress")
async def progress():
    with _lock:
        return dict(job)


@app.get("/download")
async def download():
    if not ZIP_PATH.exists():
        return JSONResponse(
            {"ok": False, "error": "ZIP not ready yet."}, status_code=404
        )
    stamp = datetime.now().strftime("%Y%m%d")
    return FileResponse(
        ZIP_PATH,
        media_type="application/zip",
        filename=f"ProPresenter_PNGs_{stamp}.zip",
    )


@app.post("/clear")
async def clear():
    """Wipe the working folder so the next day's batch starts clean."""
    with _lock:
        if job["phase"] == "converting":
            return JSONResponse(
                {"ok": False, "error": "Can't clear while converting."},
                status_code=409,
            )
    for target in (UPLOAD_DIR, OUTPUT_DIR):
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    ensure_dirs()
    with _lock:
        job.update(
            phase="idle", total=0, done=0, skipped=0, current="",
            errors=[], started=None, finished=None, zip_ready=False,
        )
    log("Working folder cleared.")
    return {"ok": True}


# Serve the single-page UI at "/".
app.mount("/", StaticFiles(directory=str(BASE_DIR / "static"), html=True), name="static")


# ---------------------------------------------------------------------------
# Startup banner: print the LAN URL the media PC should open
# ---------------------------------------------------------------------------
def lan_ip() -> str:
    """Best-effort: the Mac's LAN IP (no traffic actually sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def banner() -> None:
    ip = lan_ip()
    bar = "=" * 56
    print("\n" + bar)
    print("  ARW -> PNG Converter is RUNNING")
    print(bar)
    print(f"  On THIS Mac:        http://localhost:{PORT}")
    print(f"  On the media PC:     http://{ip}:{PORT}")
    print(f"  Working folder:      {WORKDIR}")
    print(bar)
    print("  Open the media-PC link in a browser on the other computer.")
    print("  Press Ctrl+C here to stop the server.")
    print(bar + "\n", flush=True)


if __name__ == "__main__":
    import uvicorn

    banner()
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")
