"""
gaming_mode.py — Profile cycling, game detection, snapshot restore, haptic feedback.

Works in both SteamOS GameMode and KDE Desktop when a game is running.
"""

import threading
import time
from typing import Optional

import amd_control
import config as cfg

# How often (seconds) to poll for game start/stop
GAME_POLL_INTERVAL = 2.0

# Haptic feedback: vibration duration in milliseconds
HAPTIC_DURATION_MS = 200


class GamingMode:
    """
    Manages the gaming-mode workflow:
      - Polls for active Steam game processes
      - Snapshots GPU/CPU state on game start
      - Cycles profiles on controller trigger
      - Sends haptic feedback via evdev force-feedback
      - Restores snapshot on game exit
    """

    def __init__(self):
        self._running = False
        self._game_active = False
        self._poll_thread: Optional[threading.Thread] = None
        self._ff_device = None  # force-feedback evdev device (haptics)
        self._lock = threading.Lock()

        self._try_init_haptics()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start background game-detection polling."""
        self._running = True
        self._poll_thread = threading.Thread(
            target=self._poll_loop, daemon=True, name="GamePollThread"
        )
        self._poll_thread.start()
        print("[AMD Tweaker] Gaming mode: game detection started.")

    def stop(self) -> None:
        """Stop polling."""
        self._running = False

    # ------------------------------------------------------------------
    # Controller trigger callback
    # ------------------------------------------------------------------

    def cycle_profile(self) -> None:
        """Called when the controller trigger button is pressed in gaming mode."""
        profile = cfg.next_profile()
        amd_control.apply_profile(profile)
        print(f"[AMD Tweaker] Profile: {profile['name']}")
        self._haptic_feedback()

    # ------------------------------------------------------------------
    # Game detection loop
    # ------------------------------------------------------------------

    def _poll_loop(self) -> None:
        while self._running:
            game_running = cfg.is_game_running()

            with self._lock:
                was_active = self._game_active

            if game_running and not was_active:
                self._on_game_start()
            elif not game_running and was_active:
                self._on_game_stop()

            time.sleep(GAME_POLL_INTERVAL)

    def _on_game_start(self) -> None:
        with self._lock:
            self._game_active = True
        state = amd_control.current_state()
        cfg.save_snapshot(
            gpu_power=state["gpu_power"],
            cpu_power=state["cpu_power"],
            game_active=True,
        )
        print(
            f"[AMD Tweaker] Game detected — snapshot saved "
            f"(GPU:{state['gpu_power']}, CPU:{state['cpu_power']})"
        )

    def _on_game_stop(self) -> None:
        with self._lock:
            self._game_active = False
        snapshot = cfg.get_snapshot()
        print(
            f"[AMD Tweaker] Game exited — restoring snapshot "
            f"(GPU:{snapshot['gpu_power']}, CPU:{snapshot['cpu_power']})"
        )
        amd_control.set_gpu_power(snapshot["gpu_power"])
        amd_control.set_cpu_power(snapshot["cpu_power"])
        # Mark snapshot as inactive
        cfg.save_snapshot(
            gpu_power=snapshot["gpu_power"],
            cpu_power=snapshot["cpu_power"],
            game_active=False,
        )

    @property
    def game_active(self) -> bool:
        with self._lock:
            return self._game_active

    # ------------------------------------------------------------------
    # Haptic feedback
    # ------------------------------------------------------------------

    def _try_init_haptics(self) -> None:
        """Try to find a force-feedback capable evdev device for the controller."""
        try:
            import evdev
            for path in evdev.list_devices():
                try:
                    dev = evdev.InputDevice(path)
                    caps = dev.capabilities()
                    if evdev.ecodes.EV_FF in caps:
                        self._ff_device = dev
                        print(f"[AMD Tweaker] Haptic device: {dev.name} ({path})")
                        return
                except (PermissionError, OSError):
                    continue
        except ImportError:
            pass
        # Haptics unavailable — not fatal
        self._ff_device = None

    def _haptic_feedback(self) -> None:
        """Vibrate the controller once if force-feedback is available."""
        if self._ff_device is None:
            return
        try:
            import evdev
            from evdev import ff

            rumble = ff.Rumble(strong_magnitude=0x8000, weak_magnitude=0x4000)
            duration_ms = HAPTIC_DURATION_MS
            effect = ff.Effect(
                evdev.ecodes.FF_RUMBLE,
                -1,  # id (will be assigned)
                0,   # direction
                ff.Trigger(0, 0),
                ff.Replay(duration_ms, 0),
                ff.EffectType(ff_rumble_effect=rumble),
            )
            effect_id = self._ff_device.upload_effect(effect)
            self._ff_device.write(
                evdev.ecodes.EV_FF, effect_id, 1
            )
            # Wait, then erase
            threading.Timer(
                duration_ms / 1000 + 0.1,
                self._cleanup_haptic,
                args=(effect_id,),
            ).start()
        except Exception as e:
            # Haptics are optional; never crash on failure
            print(f"[AMD Tweaker] Haptic error (non-fatal): {e}")

    def _cleanup_haptic(self, effect_id: int) -> None:
        try:
            if self._ff_device:
                self._ff_device.erase_effect(effect_id)
        except Exception:
            pass
