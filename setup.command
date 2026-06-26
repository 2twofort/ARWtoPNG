#!/bin/bash
# Double-click this ONCE to install everything the converter needs.
# It is safe to run again later; it just re-checks the install.

cd "$(dirname "$0")" || exit 1

echo "============================================="
echo "  Setting up the ARW -> PNG Converter"
echo "============================================="

# Find Python 3.
PY=$(command -v python3)
if [ -z "$PY" ]; then
  echo "ERROR: Python 3 is not installed."
  echo "Install it from https://www.python.org/downloads/ then run this again."
  read -r -p "Press Return to close..."
  exit 1
fi
echo "Using: $($PY --version)"

# Create the isolated environment if needed.
if [ ! -d ".venv" ]; then
  echo "Creating environment (.venv)..."
  "$PY" -m venv .venv || { echo "Failed to create .venv"; read -r -p "Press Return..."; exit 1; }
fi

echo "Installing libraries (this can take a few minutes the first time)..."
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r requirements.txt || {
  echo "Install failed. Check your internet connection and try again."
  read -r -p "Press Return to close..."
  exit 1
}

echo
echo "============================================="
echo "  Setup complete!"
echo "  Now double-click  start.command  to run it."
echo "============================================="
read -r -p "Press Return to close..."
