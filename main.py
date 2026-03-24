#!/usr/bin/env python3
"""
main.py — Entry point and supervisor for AMD Performance Tweaker.

Usage:
  python3 main.py [--device /dev/input/eventX] [--gaming] [--desktop]

Flags:
  --device PATH   Force a specific /dev/input/eventX path for the controller.
  --gaming        Force gaming mode (skip auto-detection).
  --desktop       Force desktop mode (skip auto-detection).
"""

import argparse
import signal
import sys
import time

import config as cfg
import amd_control
from controller_listener import ControllerListener
from gaming_mode import GamingMode


# ---------------------------------------------------------------------------
# Mode detection
# ---------------------------------------------------------------------------

def detect_mode(force_gaming: bool = False, force_desktop: bool = False) -> str:
    """Return "gaming" or "desktop"."""
    if force_gaming:
        return "gaming"
    if force_desktop:
        return "desktop"
    return "gaming" if cfg.is_steamos_gamemode() else "desktop"


# ---------------------------------------------------------------------------
# Desktop-mode overlay (lazy import so GTK isn't required in gaming mode)
# ---------------------------------------------------------------------------

_overlay = None


def get_overlay():
    global _overlay
    if _overlay is None:
        from overlay import OverlayMenu, ensure_gtk_running
        ensure_gtk_running()
        _overlay = OverlayMenu()
    return _overlay


def desktop_trigger() -> None:
    """Called when controller button pressed in desktop mode."""
    print("[AMD Tweaker] Desktop trigger — opening overlay menu.")
    get_overlay().show_menu()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="AMD Performance Tweaker")
    parser.add_argument(
        "--device",
        metavar="PATH",
        help="Force a specific /dev/input/eventX for the controller",
    )
    parser.add_argument(
        "--gaming",
        action="store_true",
        help="Force gaming mode",
    )
    parser.add_argument(
        "--desktop",
        action="store_true",
        help="Force desktop mode",
    )
    args = parser.parse_args()

    mode = detect_mode(force_gaming=args.gaming, force_desktop=args.desktop)
    print(f"[AMD Tweaker] Starting in {mode.upper()} mode.")

    # --- Gaming-mode supervisor ---
    gaming = GamingMode()
    gaming.start()

    # --- Controller listener ---
    listener = ControllerListener(
        on_desktop_trigger=desktop_trigger,
        on_gaming_trigger=gaming.cycle_profile,
        is_gaming_mode_fn=lambda: (mode == "gaming" or gaming.game_active),
        device_path=args.device,
    )
    listener.start()

    # --- GTK main loop (desktop mode) ---
    if mode == "desktop":
        try:
            from overlay import ensure_gtk_running
            ensure_gtk_running()
        except ImportError:
            print("[AMD Tweaker] GTK4 unavailable — running without overlay.")

    # --- Shutdown handler ---
    def _shutdown(signum, frame):
        print("\n[AMD Tweaker] Shutting down…")
        listener.stop()
        gaming.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    print("[AMD Tweaker] Running. Press Ctrl+C to quit.")
    print(
        "[AMD Tweaker] Controller: hold Select button "
        f"({'show menu' if mode == 'desktop' else 'cycle profile'})"
    )

    # Keep the main thread alive
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        _shutdown(None, None)


if __name__ == "__main__":
    main()
