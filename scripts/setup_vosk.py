#!/usr/bin/env python3
"""Download and extract the Vosk speech-recognition model for Aura.

Usage::

    python scripts/setup_vosk.py

The model is downloaded from https://alphacephei.com/vosk/models and
extracted into the ``models/`` directory at the project root.  If the
model directory already exists, the download is skipped.
"""

from __future__ import annotations

import os
import sys
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

MODEL_NAME = "vosk-model-small-en-us-0.15"
MODEL_URL = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"

# Resolve project root (parent of the scripts/ directory)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = PROJECT_ROOT / "models"
MODEL_DIR = MODELS_DIR / MODEL_NAME


def _progress_hook(block_num: int, block_size: int, total_size: int) -> None:
    """Print a simple progress bar to stderr."""
    downloaded = block_num * block_size
    if total_size > 0:
        percent = min(downloaded * 100 / total_size, 100)
        bar_len = 40
        filled = int(bar_len * percent / 100)
        bar = "█" * filled + "░" * (bar_len - filled)
        sys.stderr.write(f"\r  [{bar}] {percent:5.1f}%  ({downloaded // 1024:,} KB)")
        sys.stderr.flush()
    else:
        sys.stderr.write(f"\r  Downloaded {downloaded // 1024:,} KB...")
        sys.stderr.flush()


def main() -> None:
    """Download and extract the Vosk model."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    if MODEL_DIR.exists() and any(MODEL_DIR.iterdir()):
        print(f"✓ Model already exists at {MODEL_DIR}")
        print("  Skipping download.")
        return

    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Downloading Vosk model: {MODEL_NAME}")
    print(f"  URL: {MODEL_URL}")
    print(f"  Destination: {MODEL_DIR}")
    print()

    # Download to a temporary file first
    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".zip")
    os.close(tmp_fd)

    try:
        urllib.request.urlretrieve(MODEL_URL, tmp_path, reporthook=_progress_hook)
        print("\n")

        print("Extracting model...")
        with zipfile.ZipFile(tmp_path, "r") as zf:
            zf.extractall(str(MODELS_DIR))

        # Verify extraction
        if not MODEL_DIR.exists():
            # Some zips have an extra wrapper directory
            extracted_dirs = [
                d for d in MODELS_DIR.iterdir()
                if d.is_dir() and MODEL_NAME in d.name
            ]
            if extracted_dirs:
                # Rename the first match
                extracted_dirs[0].rename(MODEL_DIR)

        if MODEL_DIR.exists() and any(MODEL_DIR.iterdir()):
            print(f"✓ Model extracted successfully to {MODEL_DIR}")
        else:
            print("✗ Extraction succeeded but model directory is empty or missing.",
                  file=sys.stderr)
            sys.exit(1)

    except KeyboardInterrupt:
        print("\n\nDownload cancelled.")
        sys.exit(1)
    except urllib.error.URLError as exc:
        print(f"\n✗ Download failed: {exc}", file=sys.stderr)
        sys.exit(1)
    except zipfile.BadZipFile:
        print("\n✗ Downloaded file is not a valid ZIP archive.", file=sys.stderr)
        sys.exit(1)
    finally:
        # Clean up temporary file
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


if __name__ == "__main__":
    main()
