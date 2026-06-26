# ARW → PNG Converter (for ProPresenter)

Turns a day's Sony **ARW** raw photos into **ProPresenter-ready PNG** files
(4K, sRGB, 8-bit), in big batches. Everything runs on **this Mac** — the other
computer just uses a web page over Wi-Fi. Nothing is processed in the browser.

---

## ⭐ First-time setup (do once)

1. Double-click **`setup.command`**.
   - A black Terminal window opens and installs what's needed. This can take a
     few minutes the first time. Wait for **"Setup complete!"**, then close it.

That's it. You won't need to do setup again.

> **macOS blocks the file?** If you see *"cannot be opened because it is from an
> unidentified developer"* or *"Apple could not verify it is free of malware"*,
> macOS is quarantining the downloaded files. The right-click → **Open** trick
> often fails on `.command` files. Fastest fix — open **Terminal** and run (drag
> the folder onto the Terminal window to fill in its path):
>
> ```bash
> xattr -dr com.apple.quarantine /path/to/ARWtoPNG && chmod +x /path/to/ARWtoPNG/*.command
> ```
>
> Then double-click `setup.command` again — it opens cleanly.
>
> No Terminal handy? Try to open the file, then go to **System Settings →
> Privacy & Security**, scroll to the bottom, and click **"Open Anyway"**.

---

## ▶️ Each time you want to convert (the 3 camp days)

### On THIS Mac
1. Double-click **`start.command`**.
2. A Terminal window opens and shows two links, e.g.:

   ```
   On the media PC:     http://10.0.0.160:8000
   ```

3. **Leave this window open** the whole time. (It keeps the Mac awake for you.)
   To stop later, just close the window.

### On the media-team PC (same Wi-Fi)
4. Open a web browser and type in the **"media PC"** link shown above.
5. **1 · Choose ARW files** → select the day's photos.
6. **2 · Upload & Convert** → watch the progress bar.
   - Uploading ~15 GB over Wi-Fi is the slow part — be patient. 5 GHz Wi-Fi or
     a cable is much faster.
7. **3 · Download ZIP of PNGs** → unzip → load into ProPresenter.

### Starting a new day
- Click **"Clear working folder"** on the web page to wipe the previous day's
  files off the Mac before the next batch. (Your originals on the PC are never
  touched.)

---

## Good to know

- **Your original ARW files are safe.** The tool only reads copies that get
  uploaded; it never changes, moves, or deletes your photos. Keep the ARWs —
  they're your real editing masters for Lightroom later. The PNGs are just for
  projection.
- **A few bad files won't stop the batch.** Anything unreadable is skipped and
  listed at the end; everything else still converts.
- **Where the files go:** a `work` folder next to this README (uploads + PNGs +
  the ZIP). To use an external drive instead, open `start.command` in
  TextEdit and follow the comment about `ARW2PNG_WORKDIR`.

## If the media PC can't open the link
- Make sure both computers are on the **same Wi-Fi network**.
- macOS may ask to **allow incoming connections** for Python the first time you
  run `start.command` — click **Allow**. (System Settings → Network → Firewall,
  if you need to check.)
- Re-type the exact "media PC" link from the Terminal window (the numbers can
  change if the Mac's address changes).

## ✅ Before you rely on it (recommended quick test)
Run one real batch with a handful of actual ARWs and confirm a resulting PNG
**loads in ProPresenter**. Throw a non-photo file into the batch too — it should
be skipped and the rest should still finish.

---

## For the technically curious
- `convert.py` — the per-file ARW→PNG pipeline (rawpy + Pillow).
- `server.py` — the local web server (FastAPI/Uvicorn).
- `static/index.html` — the web page.
- Conversion is sequential, one file at a time off disk, to stay within the
  Mac's 8 GB memory. Output: 8-bit sRGB non-interlaced opaque-RGB PNG, long edge
  3840 px (downscale only), EXIF orientation respected.
