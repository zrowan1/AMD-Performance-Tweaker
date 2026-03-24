# AMD Performance Tweaker

A two-mode performance profile tool for CachyOS Handheld Edition (AMD 9060XT).
Switch GPU/CPU profiles with your 8BitDo 2C controller — no keyboard needed.

---

## Modes

| Mode | Trigger | Action |
|------|---------|--------|
| **Desktop (KDE)** | Hold Select button | GTK4 overlay menu appears — pick GPU/CPU power, save profile |
| **Gaming** | Hold Select button | Cycles through profiles instantly, haptic feedback confirms switch |

On **game start**, the current state is snapshotted. On **game exit**, settings are automatically restored to pre-game state.

---

## Requirements

### System packages (CachyOS / Arch)
```bash
sudo pacman -S python python-pip gtk4 python-gobject
```

### Python packages
```bash
pip install evdev pyxdg
```

### AMD tools
`rocm-smi` is typically pre-installed on CachyOS. Verify:
```bash
rocm-smi --version
```

---

## Installation

```bash
git clone https://github.com/zrowan1/amd-performance-tweaker.git
cd amd-performance-tweaker
pip install evdev pyxdg
chmod +x main.py
```

---

## Usage

### Auto-detect mode
```bash
python3 main.py
```

### Force desktop mode
```bash
python3 main.py --desktop
```

### Force gaming mode
```bash
python3 main.py --gaming
```

### Specify controller device
```bash
python3 main.py --device /dev/input/event3
```

---

## Controller Setup

Your 8BitDo 2C must be in **Linux Input Mode** (not XInput or Switch mode).

**Find your controller device:**
```bash
ls -la /dev/input/event*
evtest /dev/input/eventX   # press buttons and watch for events
```

**Permission fix** (if you get "Permission denied"):
```bash
sudo usermod -aG input $USER
# Log out and back in
```

---

## Profiles

Profiles are stored in `profiles.json`. Default profiles:

| Profile | GPU | CPU |
|---------|-----|-----|
| `Cyberpunk_Heavy` | performance | efficiency |
| `Cyberpunk_Light` | balanced | balanced |
| `Default` | balanced | balanced |

Add/edit profiles via the Desktop overlay menu, or edit `profiles.json` directly.

---

## Permissions

CPU governor and GPU power may require elevated privileges.

**Option A — Add user to video group:**
```bash
sudo usermod -aG video $USER
```

**Option B — Run with sudo (not recommended for desktop use):**
```bash
sudo python3 main.py
```

**Option C — systemd user service with polkit** (see below).

---

## Auto-start (systemd user service)

Create `~/.config/systemd/user/amd-perf-tweaker.service`:

```ini
[Unit]
Description=AMD Performance Tweaker
After=graphical-session.target

[Service]
ExecStart=/usr/bin/python3 /path/to/amd-perf-tweaker/main.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=graphical-session.target
```

Enable and start:
```bash
systemctl --user daemon-reload
systemctl --user enable --now amd-perf-tweaker
systemctl --user status amd-perf-tweaker
```

---

## File Structure

```
amd-perf-tweaker/
├── main.py                # Entry point, supervisor, mode detection
├── controller_listener.py  # 8BitDo evdev input → route to correct mode
├── overlay.py             # GTK4 overlay menu (desktop mode)
├── gaming_mode.py         # Profile cycling, game detection, snapshot restore
├── amd_control.py         # rocm-smi + cpufreq sysfs interface
├── config.py              # Profile management, mode detection, snapshot I/O
├── profiles.json          # Your profiles + current state
└── README.md
```

---

## Troubleshooting

**Controller not detected:**
- Check `ls /dev/input/event*` before and after plugging in the controller
- Ensure 8BitDo is in Linux Input Mode (hold Start+B at power-on)
- Use `--device /dev/input/eventX` to specify manually

**GTK overlay doesn't appear:**
- Ensure `gtk4` and `python-gobject` are installed
- Check `DISPLAY` / `WAYLAND_DISPLAY` env vars are set

**GPU settings not applying:**
- Verify `rocm-smi` is installed: `which rocm-smi`
- Check you're in the `video` group: `groups $USER`

**CPU governor not changing:**
- Some governors (e.g. `schedutil`) may not be available on all kernels
- The tool auto-falls-back to an available governor
- Check available governors: `cat /sys/devices/system/cpu/cpufreq/policy0/scaling_available_governors`
