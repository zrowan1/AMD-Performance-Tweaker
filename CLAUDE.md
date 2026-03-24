# AMD Performance Tweaker – Project Plan (Two-Mode Edition)

## 🎮 What We're Building

A tool that works in **two modes** and lets you switch performance profiles via your 8BitDo 2C controller:

1. **KDE Desktop Mode:** Controller button → visual GTK menu → select settings → save as profile
2. **SteamOS GameMode:** Controller button → cycle through preset profiles → haptic feedback = "profile switched"

For CachyOS Handheld Edition (KDE Plasma, Wayland, AMD 9060XT).

**Setup Context:** Running CachyOS Handheld Edition on desktop PC (home theater setup). This means full desktop GPU/CPU power available, but handheld-optimized kernel/systemd. Standard `/dev/input` and `rocm-smi` commands apply, but thermal/power behavior may differ from actual handheld devices.

**Use cases:**
- *Setup (Desktop):* Create profiles: "Cyberpunk_Heavy" (GPU high, CPU low), "Cyberpunk_Light" (GPU balanced), "Default"
- *Gaming (Desktop OR SteamOS):* Button press → cycle through profiles → confirm with button, done
- *Game exit:* Game closes → Tool detects → **Restore GPU/CPU to state BEFORE profile was applied** (snapshot restore)

---

## 📋 Project Structure

```
amd-perf-tweaker/
├── main.py                 # Entry point, supervisor, mode detection
├── controller_listener.py   # Listen to 8BitDo input, route to correct mode
├── overlay.py              # GTK window (desktop mode setup)
├── gaming_mode.py          # Profile cycling (desktop + SteamOS gaming mode)
├── amd_control.py          # Interface with AMD GPU via rocm-smi
├── config.py               # Load/manage profiles, mode detection
├── profiles.json           # Performance profiles stored here
└── README.md               # Setup instructions
```

---

## 🔧 How It Works (Flowchart)

### **Mode 1: Desktop Setup**
```
[Tool starts in KDE]
    ↓
[Listen for controller input]
    ↓
[User presses button XYZ]
    ↓
[Show GTK overlay menu]
    ├─ GPU Power: O Performance O Balanced O Efficiency
    ├─ CPU Power: O Performance O Balanced O Efficiency
    └─ [Save as Profile] [Cancel]
    ↓
[User selects settings]
    ↓
[Apply AMD GPU/CPU via rocm-smi]
    ↓
[Save as profile in profiles.json]
    ↓
[Menu closes, back to desktop/game]
```

### **Mode 2: Gaming (Desktop OR SteamOS)**
```
[Tool runs in background]
    ↓
[Monitor: Are Steam processes active?]
    ├─ YES: Game is running
    │   ↓
    │   [Snapshot: save current GPU/CPU state]
    │   ↓
    │   [Wait for controller input]
    │   ↓
    │   [User presses button XYZ]
    │   ↓
    │   [Cycle to next profile]
    │   ↓
    │   [Apply AMD settings (instant)]
    │   ↓
    │   [Haptic feedback (controller vibrates)]
    │   ↓
    │   [Back to game]
    │
    └─ NO: No game running
        ↓
        [Game detection: monitor Steam processes]
        ↓
        [Game closed? Restore to SNAPSHOT]
        ↓
        [Back to idle]
```

---

## 🎯 Features (MVP – Minimum Viable Product)

### 1. **Controller Listener**
- Listen to `/dev/input/eventX` (8BitDo 2C controller)
- Detect when specific button is held (e.g., Select button)
- **Desktop mode:** Trigger overlay menu
- **Gaming mode:** Cycle to next profile

**Why:** Keep your hands on the controller, no keyboard needed.

### 2. **Dual Mode Detection**
- Detect if you're in **KDE desktop** or **SteamOS GameMode**
- Automatically switch between two workflows

**Why:** Same tool, two different use cases.

### 3. **Performance Profiles (JSON)**
Storage format:
```json
{
  "profiles": [
    {
      "name": "Cyberpunk_Heavy",
      "gpu_power": "performance",
      "cpu_power": "efficiency"
    },
    {
      "name": "Cyberpunk_Light",
      "gpu_power": "balanced",
      "cpu_power": "balanced"
    },
    {
      "name": "Default",
      "gpu_power": "balanced",
      "cpu_power": "balanced"
    }
  ],
  "current_profile_index": 0,
  "state_snapshot": {
    "gpu_power": "balanced",
    "cpu_power": "balanced",
    "timestamp": 1711270800,
    "game_active": false
  }
}
```

**state_snapshot:** Saved state BEFORE profile was applied. Used for restore on game exit.

**Why:** Simple, easy to modify, you define which profiles exist.

### 4. **Overlay Menu (Desktop Mode Only – GTK)**
Small window that appears when you press controller button in KDE:
```
┌─────────────────────────────┐
│ Performance Profile Editor   │
├─────────────────────────────┤
│ GPU Power                   │
│ ◉ Performance               │  (radio button)
│ ○ Balanced                  │
│ ○ Efficiency                │
├─────────────────────────────┤
│ CPU Power                   │
│ ○ Performance               │
│ ◉ Balanced                  │
│ ○ Efficiency                │
├─────────────────────────────┤
│ Save as: [Cyberpunk_Heavy] │
│ [Save Profile] [Cancel]     │
└─────────────────────────────┘
```

**Why:** Desktop setup, visual control.

### 5. **Gaming Mode Profile Cycling**
- Button press → Cycle: Profile 1 → 2 → 3 → 1
- Haptic feedback (controller vibrates 1x per profile)
- Console log shows: `[AMD Tweaker] Profile: Cyberpunk_Heavy`

**Why:** Fast, intuitive, works in SteamOS.

### 6. **Game Detection & Snapshot Restore**
- Monitor Steam processes: `ps aux | grep steam`
- Game active? → Snapshot current GPU/CPU state
- Game inactive? → Restore snapshot (back to original state)
- Works for Steam games AND non-Steam games (via Proton wrapper)

**Workflow:**
```
Game start → Snapshot save → Play + switch profiles → Game exit → Restore snapshot
```

**Why:** Your GPU/CPU state should return to what it was BEFORE you chose the profile, not to default.

### 7. **AMD Control**
Interface with:
- `rocm-smi` (for GPU power)
- `/sys/devices/system/cpu/` (for CPU power via cpufreq)

**Commands we use:**
```bash
# GPU power
rocm-smi --setsclk 1 2    # 0=low, 1=mid, 2=high
rocm-smi --perfmon 0      # Performance monitoring

# CPU power
echo "powersave" > /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor   # Efficiency
echo "performance" > /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor  # Performance
```

---

## 🛠️ Tech Stack Choices

| Component | Choice | Why |
|-----------|--------|-----|
| **Language** | Python 3.10+ | Easy, good for system-level, fast prototyping |
| **GUI** | GTK 4 (via PyGObject) | Native on KDE, Wayland-compatible, lightweight |
| **Controller input** | `/dev/input` (evdev) | Direct, no dependencies, real-time |
| **AMD GPU** | `rocm-smi` + sysfs | Standard on CachyOS, no install needed |
| **Auto-start** | systemd user service | Runs in background, starts with desktop |

---

## 📦 Dependencies

```bash
# System packages (CachyOS)
sudo pacman -S python python-pip gtk4 python-gobject python-evdev

# Python packages
pip install evdev pyxdg

# AMD tools (likely already installed on CachyOS)
rocm-smi
```

---

## 🚀 Setup Steps (for you later)

1. **Create/clone project folder**
   ```bash
   mkdir ~/amd-perf-tweaker
   cd ~/amd-perf-tweaker
   ```

2. **Download the 6 Python files** (I'll write these)

3. **Install dependencies**
   ```bash
   pip install evdev pyxdg
   ```

4. **Make executable**
   ```bash
   chmod +x main.py
   ```

5. **Test in desktop mode (KDE)**
   ```bash
   python3 main.py
   # Press controller button → overlay appears
   ```

6. **Test in gaming mode (SteamOS)**
   ```bash
   # Start SteamOS GameMode
   # Press controller button → profile cycles, no menu
   ```

7. **(Optional) Auto-start via systemd**
   - I'll write .service file
   - Works in both modes
   - `systemctl --user enable amd-perf-tweaker`

---

## 🎮 Controller Setup

Your 8BitDo 2C must be in **Linux Input Mode** (not XInput, not Switch mode).

**Check if controller is recognized:**
```bash
ls -la /dev/input/event*
# Look for which device is your controller
evtest /dev/input/eventX  # Test button presses
```

In code: we listen for whichever button you want (e.g., **Select button**).

---

## 📝 Implementation Details (what I'll write)

### `main.py`
- Supervisor loop
- **Mode detection:** `is_steamos_mode()` check (look for Steam processes)
- Start controller listener
- Start AMD control module
- Handle shutdown gracefully

### `controller_listener.py`
- Listen to `/dev/input/eventX`
- Detect button presses via evdev
- **Desktop mode:** Trigger `overlay.show_menu()`
- **Gaming mode:** Trigger `gaming_mode.cycle_profile()`

### `overlay.py` (Desktop mode only)
- GTK window (always-on-top, modal dialog)
- Radio buttons for GPU/CPU power
- "Save as Profile" input field
- Apply/Cancel buttons
- Close on Escape or click outside window

### `gaming_mode.py` (Gaming mode – no UI)
- Monitor Steam processes: `ps aux | grep steam`
- **Game start detected:** Snapshot current GPU/CPU state
- **Controller input:** Cycle through profiles, apply settings instantly
- **Game exit detected:** Restore to snapshot (original state)
- Send haptic feedback via evdev (controller vibrates)
- Console log output: `[AMD Tweaker] Switched to: Cyberpunk_Heavy`

### `amd_control.py`
- Wrapper around `rocm-smi` (subprocess calls)
- Helper functions: `set_gpu_power()`, `set_cpu_power()`
- Error handling (if rocm-smi not installed, fallback)

### `config.py`
- Load/save `profiles.json`
- Profile cycling logic (next_profile, save_profile)
- **Game detection:** Monitor Steam processes
- **Snapshot management:** Save/restore GPU/CPU state
- Mode detection (KDE vs SteamOS)

### `profiles.json`
- Pre-filled with 3 default profiles
- User can add/edit profiles via overlay

---

## ⚠️ Known Challenges

1. **Permissions:** GPU/CPU power adjustment sometimes requires `sudo`
   - **Solution:** systemd user service with polkit, or user in `video` group

2. **Game detection (Steam processes):** Hard to reliably detect Steam processes
   - **Solution:** Listen for `steam` and `proton` processes, poll every 2 sec
   - **Edge case:** Non-Steam games run via Steam launcher = still Steam process ✅

3. **Snapshot timing:** Snapshot must be saved BEFORE profile is applied
   - **Solution:** `save_snapshot()` call, THEN `apply_profile()`

4. **Mode detection (SteamOS vs Desktop):** Hard to reliably detect
   - **Solution:** Check for Steam processes, env variables, systemd-detect-virt

5. **rocm-smi feedback:** Sometimes delayed
   - **Solution:** Cache power state in config

---

## 🧪 Testing Checklist (for you later)

**Desktop Mode:**
- [ ] Controller button detected in KDE
- [ ] Overlay appears/closes correctly
- [ ] GPU power setting works (check with `rocm-smi`)
- [ ] CPU power setting works (check `/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor`)
- [ ] Profile saves correctly
- [ ] No lag/stutter in game when overlay is open

**Gaming Mode (SteamOS):**
- [ ] Controller button detected in SteamOS
- [ ] Button cycles through profiles (no visual menu)
- [ ] Haptic feedback felt
- [ ] Settings applied correctly in-game
- [ ] Tool works in both modes without restart

**Snapshot Restore (Critical):**
- [ ] Game start → Tool snapshots current GPU/CPU state
- [ ] Profile apply → Settings change correctly
- [ ] Game exit → Tool detects game is gone
- [ ] Game exit → Settings restore to snapshot (original state)
- [ ] Force-quit game → Snapshot restore works too

---

## 📌 Next Steps

1. I'll write the 6 Python files (main, controller_listener, overlay, gaming_mode, amd_control, config + profiles.json)
2. You: test in Claude Code (desktop first, then SteamOS)
3. You: give feedback ("this doesn't work" / "add feature X?")
4. We iterate until it's solid in both modes
5. (Optional) We make auto-start script

---

## 💡 Future Ideas (post-MVP)

- Temp monitoring (show GPU/CPU temp in overlay)
- Power consumption display
- Voice feedback: "Profile: Cyberpunk Heavy" (audio output)
- Per-game auto-detect (not manual)
- Macro binds (button X = power boost + screenshot)
- Web UI to adjust profiles (from your phone?)
- Profile templates (shared by community)

---

## 📚 Resources

- CachyOS docs: https://wiki.cachyos.org/
- SteamOS Holo: https://github.com/ValveSoftware/SteamOS
- rocm-smi docs: https://github.com/RadeonOpenCompute/ROCm/
- evdev Python: https://python-evdev.readthedocs.io/
- GTK4 Python: https://lazka.github.io/pgi-docs/

---

**Status:** Ready to code
**Complexity:** Medium-High (dual mode, game detection, snapshot logic, controller I/O, subprocess, GTK, haptic feedback)
**Est. time:** 5-6 hours coding + testing in both modes
