"""
config.py — Profile management, mode detection, snapshot logic.
"""

import json
import os
import subprocess
import time

PROFILES_FILE = os.path.join(os.path.dirname(__file__), "profiles.json")


def load_profiles() -> dict:
    with open(PROFILES_FILE, "r") as f:
        return json.load(f)


def save_profiles(data: dict) -> None:
    with open(PROFILES_FILE, "w") as f:
        json.dump(data, f, indent=2)


def get_profiles() -> list:
    return load_profiles()["profiles"]


def get_current_profile_index() -> int:
    return load_profiles()["current_profile_index"]


def get_current_profile() -> dict:
    data = load_profiles()
    idx = data["current_profile_index"]
    return data["profiles"][idx]


def next_profile() -> dict:
    """Advance to the next profile (cycling) and return it."""
    data = load_profiles()
    data["current_profile_index"] = (
        data["current_profile_index"] + 1
    ) % len(data["profiles"])
    save_profiles(data)
    return data["profiles"][data["current_profile_index"]]


def save_profile(name: str, gpu_power: str, cpu_power: str) -> None:
    """Add or update a named profile."""
    data = load_profiles()
    for profile in data["profiles"]:
        if profile["name"] == name:
            profile["gpu_power"] = gpu_power
            profile["cpu_power"] = cpu_power
            save_profiles(data)
            return
    # New profile
    data["profiles"].append(
        {"name": name, "gpu_power": gpu_power, "cpu_power": cpu_power}
    )
    save_profiles(data)


def save_snapshot(gpu_power: str, cpu_power: str, game_active: bool = True) -> None:
    """Snapshot the current state before applying a profile."""
    data = load_profiles()
    data["state_snapshot"] = {
        "gpu_power": gpu_power,
        "cpu_power": cpu_power,
        "timestamp": int(time.time()),
        "game_active": game_active,
    }
    save_profiles(data)


def get_snapshot() -> dict:
    return load_profiles()["state_snapshot"]


# ---------------------------------------------------------------------------
# Mode detection
# ---------------------------------------------------------------------------

def is_steamos_gamemode() -> bool:
    """
    Return True if we're running inside SteamOS GameMode.
    Heuristics (in order):
      1. STEAM_GAMEMODE env var
      2. SteamOS session desktop env var
      3. gamemoderun / gamescope process running
    """
    if os.environ.get("STEAM_GAMEMODE") == "1":
        return True
    if os.environ.get("SteamGamepadUI") == "1":
        return True
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    if "gamescope" in desktop or "steam" in desktop:
        return True
    try:
        result = subprocess.run(
            ["pgrep", "-x", "gamescope"],
            capture_output=True,
        )
        if result.returncode == 0:
            return True
    except FileNotFoundError:
        pass
    return False


# ---------------------------------------------------------------------------
# Game / Steam process detection
# ---------------------------------------------------------------------------

def is_game_running() -> bool:
    """Return True if a Steam game (or Proton wrapper) is active."""
    try:
        result = subprocess.run(
            ["pgrep", "-f", "steam"],
            capture_output=True,
        )
        if result.returncode != 0:
            return False
        # A bare Steam client counts, but we want an actual game.
        # Check for reaper (Steam's game process supervisor) or proton.
        for keyword in ("reaper", "proton", "SteamLaunch"):
            r = subprocess.run(
                ["pgrep", "-f", keyword],
                capture_output=True,
            )
            if r.returncode == 0:
                return True
    except FileNotFoundError:
        pass
    return False
