"""
asset_manager.py – Automated asset downloader for Gesture Shooter.

Checks for required game assets in an ``assets/`` sub-directory and
downloads any that are missing from free, open-source sources.

Images shipped with the project:
  - space_background.png  – dark starfield background
  - transparent_ship.png  – transparent PNG spaceship
  - asteroid_rock.png     – asteroid sprite

Audio assets are from OpenGameArt / public-domain sources.

If a download fails the game will gracefully fall back to procedural
graphics or silence – it will never crash.
"""

import os
import urllib.request

# ------------------------------------------------------------------ #
#  Asset directory (relative to this script)                          #
# ------------------------------------------------------------------ #
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(_SCRIPT_DIR, "assets")

# ------------------------------------------------------------------ #
#  Asset manifest: local filename → direct download URL               #
# ------------------------------------------------------------------ #
_ASSETS = {
    # ---- images --------------------------------------------------- #
    "space_background.png": (
        "https://raw.githubusercontent.com/pzUH/2D-Game-Sprites/"
        "master/background/background_0001.png"
    ),
    "transparent_ship.png": (
        "https://raw.githubusercontent.com/KenneyNL/Space-Shooter-Redux/"
        "master/PNG/playerShip1_blue.png"
    ),
    "asteroid_rock.png": (
        "https://raw.githubusercontent.com/pzUH/2D-Game-Sprites/"
        "master/asteroid/asteroid_0001.png"
    ),
    # ---- audio ---------------------------------------------------- #
    "bg_music.mp3": (
        "https://opengameart.org/sites/default/files/"
        "Orbital%20Colossus.mp3"
    ),
    "laser.wav": (
        "https://opengameart.org/sites/default/files/"
        "laser5.ogg"
    ),
    "explosion.wav": (
        "https://opengameart.org/sites/default/files/"
        "explosion.wav"
    ),
}

# ------------------------------------------------------------------ #
#  Public API                                                         #
# ------------------------------------------------------------------ #

def asset_path(filename: str) -> str:
    """Return the absolute path to an asset file."""
    return os.path.join(ASSET_DIR, filename)


def download_missing_assets() -> None:
    """Check every asset in the manifest; download those that are missing.

    Creates the ``assets/`` directory if it does not exist.
    Failures are printed but do **not** crash the game.
    """
    os.makedirs(ASSET_DIR, exist_ok=True)

    for filename, url in _ASSETS.items():
        dest = asset_path(filename)
        if os.path.isfile(dest):
            continue

        print(f"[asset_manager] Downloading {filename} ...")
        try:
            urllib.request.urlretrieve(url, dest)
            print(f"[asset_manager]   Saved -> {dest}")
        except Exception as exc:
            print(f"[asset_manager]   Failed ({exc}). "
                  "Game will use fallback graphics/silence.")
