"""Download Stockfish into the project root for the current platform."""

from __future__ import annotations

import os
import platform
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ZIP_PATH = Path("stockfish.zip")
TAR_PATH = Path("stockfish.tar")
EXTRACT_PATH = Path("stockfish_dir")


def _asset_for_platform() -> tuple[str, Path, str]:
    base = "https://github.com/official-stockfish/Stockfish/releases/latest/download/"
    if sys.platform == "win32":
        return base + "stockfish-windows-x86-64-avx2.zip", ZIP_PATH, "zip"
    arm = platform.machine().lower() in {"arm64", "aarch64"}
    if sys.platform == "darwin" and arm:
        return base + "stockfish-macos-m1-apple-silicon.tar", TAR_PATH, "tar"
    if sys.platform == "darwin":
        return base + "stockfish-macos-x86-64-avx2.tar", TAR_PATH, "tar"
    return base + "stockfish-ubuntu-x86-64-avx2.tar", TAR_PATH, "tar"


def _target_name() -> Path:
    return Path("stockfish.exe") if sys.platform == "win32" else Path("stockfish")


def _is_stockfish_binary(name: str) -> bool:
    lower = name.lower()
    if "stockfish" not in lower:
        return False
    if sys.platform == "win32":
        return lower.endswith(".exe")
    return not lower.endswith((".md", ".txt", ".pdf"))


def setup_stockfish() -> int:
    if sys.platform.startswith("linux") and platform.machine().lower() in {"arm64", "aarch64"}:
        print("No ready-made download for this computer. Run: sudo apt install stockfish")
        return 1
    url, archive_path, kind = _asset_for_platform()
    target = _target_name()
    print(f"Downloading Stockfish from {url}...")
    try:
        urllib.request.urlretrieve(url, archive_path)
        print("Download complete. Extracting...")

        if EXTRACT_PATH.exists():
            shutil.rmtree(EXTRACT_PATH)
        EXTRACT_PATH.mkdir(parents=True, exist_ok=True)

        if kind == "zip":
            with zipfile.ZipFile(archive_path, "r") as zip_ref:
                zip_ref.extractall(EXTRACT_PATH)
        else:
            with tarfile.open(archive_path, "r:*") as tar_ref:
                tar_ref.extractall(EXTRACT_PATH)

        exe_path: Path | None = None
        for root, _dirs, files in os.walk(EXTRACT_PATH):
            for file in files:
                if not _is_stockfish_binary(file):
                    continue
                candidate = Path(root) / file
                if sys.platform == "win32" or os.access(candidate, os.X_OK):
                    exe_path = candidate
                    break
                if exe_path is None:
                    exe_path = candidate
            if exe_path is not None and (
                sys.platform == "win32" or os.access(exe_path, os.X_OK)
            ):
                break

        if exe_path is None:
            print("Could not find Stockfish executable in the archive.")
            return 1

        if target.exists():
            target.unlink()
        shutil.move(str(exe_path), target)
        if sys.platform != "win32":
            target.chmod(target.stat().st_mode | 0o111)
        print(f"Moved executable to {target.resolve()}")

        archive_path.unlink(missing_ok=True)
        shutil.rmtree(EXTRACT_PATH, ignore_errors=True)
        print("Cleanup complete.")
        return 0
    except Exception as exc:  # noqa: BLE001 - CLI helper should surface any failure
        print(f"Error setting up stockfish: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(setup_stockfish())
