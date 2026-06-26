#!/bin/bash
# Double-click this to START the converter.
# Leave this window OPEN while the media team is using it.
# Close the window (or press Ctrl+C) to stop the server.

cd "$(dirname "$0")" || exit 1

if [ ! -d ".venv" ]; then
  echo "It looks like setup hasn't run yet."
  echo "Double-click  setup.command  first, then run this again."
  read -r -p "Press Return to close..."
  exit 1
fi

# OPTIONAL: to save the output on an external drive instead of the internal SSD,
# remove the leading '#' on the next line and edit the path to your drive.
# export ARW2PNG_WORKDIR="/Volumes/MyDrive/arw2png_work"

# 'caffeinate' keeps the Mac awake while the server runs so it doesn't sleep
# mid-batch. The server prints the link the media PC should open.
exec caffeinate -i .venv/bin/python server.py
