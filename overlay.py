"""
overlay.py — GTK4 overlay menu for Desktop Mode.

Shows a floating window with radio buttons to configure GPU/CPU power,
a profile name entry, and Save/Cancel buttons.
"""

import threading
from typing import Callable, Optional

try:
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk, GLib
    GTK_AVAILABLE = True
except (ImportError, ValueError):
    GTK_AVAILABLE = False

import amd_control
import config as cfg


class OverlayMenu:
    """
    Manages a single GTK4 window instance.
    Call show_menu() from any thread; it marshals into the GTK main loop.
    """

    def __init__(self, on_profile_saved: Optional[Callable[[str], None]] = None):
        """
        on_profile_saved: optional callback invoked with the profile name after saving.
        """
        self._on_saved = on_profile_saved
        self._window: Optional["Gtk.Window"] = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Public API (thread-safe)
    # ------------------------------------------------------------------

    def show_menu(self) -> None:
        """Open (or raise) the overlay window."""
        if not GTK_AVAILABLE:
            print(
                "[AMD Tweaker] GTK4 not available — overlay disabled.\n"
                "  Install: sudo pacman -S gtk4 python-gobject"
            )
            return
        GLib.idle_add(self._open_window)

    def close_menu(self) -> None:
        """Close the overlay window if open."""
        GLib.idle_add(self._close_window)

    # ------------------------------------------------------------------
    # GTK internals (must run on the GTK thread)
    # ------------------------------------------------------------------

    def _open_window(self) -> bool:
        with self._lock:
            if self._window is not None:
                self._window.present()
                return False  # already open

            win = Gtk.Window(title="AMD Performance Tweaker")
            win.set_default_size(340, -1)
            win.set_resizable(False)
            # Keep on top of other windows
            win.set_keep_above(True)

            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            vbox.set_margin_top(16)
            vbox.set_margin_bottom(16)
            vbox.set_margin_start(16)
            vbox.set_margin_end(16)
            win.set_child(vbox)

            # --- GPU section ---
            vbox.append(self._section_label("GPU Power"))
            gpu_frame, gpu_radios = self._radio_group(
                ["Performance", "Balanced", "Efficiency"]
            )
            vbox.append(gpu_frame)

            # --- CPU section ---
            vbox.append(self._section_label("CPU Power"))
            cpu_frame, cpu_radios = self._radio_group(
                ["Performance", "Balanced", "Efficiency"]
            )
            vbox.append(cpu_frame)

            # Pre-select current values
            state = amd_control.current_state()
            self._set_radio(gpu_radios, state["gpu_power"])
            self._set_radio(cpu_radios, state["cpu_power"])

            # --- Profile name entry ---
            vbox.append(self._section_label("Save as Profile"))
            name_entry = Gtk.Entry()
            name_entry.set_text("My_Profile")
            vbox.append(name_entry)

            # --- Buttons ---
            btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            btn_box.set_halign(Gtk.Align.END)
            vbox.append(btn_box)

            save_btn = Gtk.Button(label="Save Profile")
            cancel_btn = Gtk.Button(label="Cancel")
            btn_box.append(save_btn)
            btn_box.append(cancel_btn)

            # Signals
            save_btn.connect(
                "clicked",
                self._on_save,
                gpu_radios,
                cpu_radios,
                name_entry,
                win,
            )
            cancel_btn.connect("clicked", lambda _: self._close_window())

            key_ctrl = Gtk.EventControllerKey()
            key_ctrl.connect("key-pressed", self._on_key)
            win.add_controller(key_ctrl)

            win.connect("close-request", self._on_close_request)

            self._window = win
            win.present()

        return False  # GLib.idle_add return value

    def _close_window(self) -> bool:
        with self._lock:
            if self._window is not None:
                self._window.close()
                self._window = None
        return False

    def _on_close_request(self, win: "Gtk.Window") -> bool:
        with self._lock:
            self._window = None
        return False  # allow default close

    def _on_key(self, ctrl, keyval, keycode, state) -> bool:
        # Close on Escape
        from gi.repository import Gdk
        if keyval == Gdk.KEY_Escape:
            self._close_window()
            return True
        return False

    def _on_save(
        self,
        btn: "Gtk.Button",
        gpu_radios: list,
        cpu_radios: list,
        name_entry: "Gtk.Entry",
        win: "Gtk.Window",
    ) -> None:
        gpu_power = self._get_radio_value(gpu_radios)
        cpu_power = self._get_radio_value(cpu_radios)
        profile_name = name_entry.get_text().strip() or "Unnamed"

        # Apply immediately
        amd_control.set_gpu_power(gpu_power)
        amd_control.set_cpu_power(cpu_power)

        # Save to profiles.json
        cfg.save_profile(profile_name, gpu_power, cpu_power)

        print(f"[AMD Tweaker] Profile saved: {profile_name} (GPU:{gpu_power}, CPU:{cpu_power})")

        if self._on_saved:
            self._on_saved(profile_name)

        self._close_window()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _section_label(text: str) -> "Gtk.Label":
        lbl = Gtk.Label(label=f"<b>{text}</b>")
        lbl.set_use_markup(True)
        lbl.set_halign(Gtk.Align.START)
        return lbl

    @staticmethod
    def _radio_group(labels: list) -> tuple:
        """Return (frame, list_of_(label, check_button)) pairs."""
        frame = Gtk.Frame()
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        vbox.set_margin_top(8)
        vbox.set_margin_bottom(8)
        vbox.set_margin_start(8)
        vbox.set_margin_end(8)
        frame.set_child(vbox)

        radios = []
        group_btn = None
        for label in labels:
            btn = Gtk.CheckButton(label=label)
            if group_btn is None:
                group_btn = btn
                btn.set_active(True)
            else:
                btn.set_group(group_btn)
            vbox.append(btn)
            radios.append((label.lower(), btn))

        return frame, radios

    @staticmethod
    def _set_radio(radios: list, value: str) -> None:
        for label, btn in radios:
            if label == value.lower():
                btn.set_active(True)
                return

    @staticmethod
    def _get_radio_value(radios: list) -> str:
        for label, btn in radios:
            if btn.get_active():
                return label
        return radios[0][0]


# ---------------------------------------------------------------------------
# GTK main loop management
# ---------------------------------------------------------------------------

_gtk_thread: Optional[threading.Thread] = None


def ensure_gtk_running() -> None:
    """Start the GTK main loop in a background thread if not already running."""
    global _gtk_thread
    if not GTK_AVAILABLE:
        return
    if _gtk_thread is not None and _gtk_thread.is_alive():
        return

    def _run():
        app = Gtk.Application(application_id="org.amd.perf_tweaker")
        app.connect("activate", lambda a: None)
        app.run([])

    # We don't use Gtk.Application's main loop here; instead use a plain GLib loop.
    # This is simpler for a background tool.
    def _run_loop():
        from gi.repository import GLib
        loop = GLib.MainLoop()
        loop.run()

    _gtk_thread = threading.Thread(target=_run_loop, daemon=True)
    _gtk_thread.start()
