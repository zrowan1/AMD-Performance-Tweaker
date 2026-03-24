"""
controller_listener.py — Listen to 8BitDo 2C input via evdev.

Routes button events to the correct handler depending on the current mode:
  - Desktop mode  → show GTK overlay menu
  - Gaming mode   → cycle to next profile
"""

import threading
import time
from typing import Callable, Optional

try:
    import evdev
    from evdev import InputDevice, categorize, ecodes
    EVDEV_AVAILABLE = True
except ImportError:
    EVDEV_AVAILABLE = False

# ---------------------------------------------------------------------------
# Button / key codes to watch.
# 8BitDo 2C in Linux Input Mode maps "Select" to BTN_SELECT (314).
# Change TRIGGER_KEY to any key code you prefer.
# ---------------------------------------------------------------------------
TRIGGER_KEY = ecodes.BTN_SELECT if EVDEV_AVAILABLE else 314  # Select button
HOLD_SECONDS = 0.5   # How long to hold the button to trigger the action


def _find_controller() -> Optional["InputDevice"]:
    """Auto-detect the 8BitDo (or first gamepad) in /dev/input/event*."""
    if not EVDEV_AVAILABLE:
        return None
    for path in evdev.list_devices():
        try:
            dev = InputDevice(path)
            name = dev.name.lower()
            caps = dev.capabilities()
            # Prefer 8BitDo by name
            if "8bitdo" in name or "2c" in name:
                print(f"[AMD Tweaker] Controller found: {dev.name} ({path})")
                return dev
            # Fall back to any gamepad that has BTN_SELECT
            if ecodes.EV_KEY in caps and TRIGGER_KEY in caps[ecodes.EV_KEY]:
                print(f"[AMD Tweaker] Controller found: {dev.name} ({path})")
                return dev
        except (PermissionError, OSError):
            continue
    return None


class ControllerListener:
    """
    Background thread that listens for controller button events.

    Callbacks:
      on_desktop_trigger()  — called in desktop mode when trigger key held
      on_gaming_trigger()   — called in gaming mode when trigger key held
    """

    def __init__(
        self,
        on_desktop_trigger: Callable,
        on_gaming_trigger: Callable,
        is_gaming_mode_fn: Callable[[], bool],
        device_path: Optional[str] = None,
    ):
        self._on_desktop = on_desktop_trigger
        self._on_gaming = on_gaming_trigger
        self._is_gaming_mode = is_gaming_mode_fn
        self._device_path = device_path
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    def start(self) -> None:
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def _run(self) -> None:
        if not EVDEV_AVAILABLE:
            print(
                "[AMD Tweaker] evdev not available — controller input disabled.\n"
                "  Install with: pip install evdev",
            )
            return

        dev = None
        if self._device_path:
            try:
                dev = InputDevice(self._device_path)
                print(f"[AMD Tweaker] Using controller: {dev.name} ({self._device_path})")
            except (PermissionError, OSError) as e:
                print(f"[AMD Tweaker] Cannot open {self._device_path}: {e}")

        # Retry auto-detection until a device is found or we're stopped
        while dev is None and not self._stop_event.is_set():
            dev = _find_controller()
            if dev is None:
                print("[AMD Tweaker] No controller found, retrying in 5s…")
                self._stop_event.wait(5)

        if dev is None:
            return

        press_time: Optional[float] = None

        try:
            for event in dev.read_loop():
                if self._stop_event.is_set():
                    break
                if event.type != ecodes.EV_KEY:
                    continue
                if event.code != TRIGGER_KEY:
                    continue

                key_event = categorize(event)

                if key_event.keystate == key_event.key_down:
                    press_time = time.monotonic()

                elif key_event.keystate == key_event.key_up:
                    if press_time is not None:
                        held = time.monotonic() - press_time
                        press_time = None
                        if held >= HOLD_SECONDS:
                            self._dispatch()

        except OSError as e:
            if not self._stop_event.is_set():
                print(f"[AMD Tweaker] Controller disconnected: {e}")

    def _dispatch(self) -> None:
        if self._is_gaming_mode():
            threading.Thread(target=self._on_gaming, daemon=True).start()
        else:
            threading.Thread(target=self._on_desktop, daemon=True).start()
