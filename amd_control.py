"""
amd_control.py — Interface with AMD GPU (rocm-smi) and CPU (cpufreq sysfs).
"""

import glob
import subprocess
import sys

# ---------------------------------------------------------------------------
# GPU control via rocm-smi
# ---------------------------------------------------------------------------

# Mapping: friendly name → rocm-smi sclk level (0=low, 1=mid, 2=high)
GPU_LEVELS = {
    "efficiency": "0",
    "balanced": "1",
    "performance": "2",
}


def set_gpu_power(level: str) -> bool:
    """
    Apply a GPU power level via rocm-smi.
    level: "efficiency" | "balanced" | "performance"
    Returns True on success.
    """
    sclk = GPU_LEVELS.get(level)
    if sclk is None:
        print(f"[AMD Tweaker] Unknown GPU level: {level}", file=sys.stderr)
        return False

    try:
        # rocm-smi --setsclk <level>
        result = subprocess.run(
            ["rocm-smi", "--setsclk", sclk],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            print(f"[AMD Tweaker] GPU power set to: {level} (sclk {sclk})")
            return True
        else:
            print(
                f"[AMD Tweaker] rocm-smi error: {result.stderr.strip()}",
                file=sys.stderr,
            )
            return False
    except FileNotFoundError:
        print(
            "[AMD Tweaker] rocm-smi not found — GPU control unavailable.",
            file=sys.stderr,
        )
        return False


def get_gpu_power() -> str:
    """
    Read the current GPU performance level from rocm-smi.
    Returns "performance", "balanced", or "efficiency" (best-effort).
    Falls back to "balanced" on error.
    """
    try:
        result = subprocess.run(
            ["rocm-smi", "--showperflevel"],
            capture_output=True,
            text=True,
        )
        output = result.stdout.lower()
        if "high" in output or "performance" in output:
            return "performance"
        if "low" in output or "efficiency" in output:
            return "efficiency"
        return "balanced"
    except FileNotFoundError:
        return "balanced"


# ---------------------------------------------------------------------------
# CPU control via cpufreq sysfs
# ---------------------------------------------------------------------------

CPU_GOVERNORS = {
    "efficiency": "powersave",
    "balanced": "schedutil",
    "performance": "performance",
}


def _cpu_policy_paths() -> list:
    """Return cpufreq policy dirs (prefer policy* over cpu* for modern kernels)."""
    paths = sorted(glob.glob("/sys/devices/system/cpu/cpufreq/policy*/scaling_governor"))
    if paths:
        return paths
    # Fallback: per-cpu paths
    return sorted(glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor"))


def set_cpu_power(level: str) -> bool:
    """
    Apply a CPU power governor.
    level: "efficiency" | "balanced" | "performance"
    Returns True if at least one CPU was updated.
    """
    governor = CPU_GOVERNORS.get(level)
    if governor is None:
        print(f"[AMD Tweaker] Unknown CPU level: {level}", file=sys.stderr)
        return False

    paths = _cpu_policy_paths()
    if not paths:
        print("[AMD Tweaker] No cpufreq paths found.", file=sys.stderr)
        return False

    # Try schedutil first; fall back to ondemand if unavailable
    fallback_governor = governor
    success = False
    for path in paths:
        try:
            avail_path = path.replace("scaling_governor", "scaling_available_governors")
            available = []
            try:
                with open(avail_path, "r") as f:
                    available = f.read().split()
            except OSError:
                pass

            chosen = governor
            if available and chosen not in available:
                # Try reasonable fallbacks
                fallbacks = ["ondemand", "powersave", "performance"]
                for fb in fallbacks:
                    if fb in available:
                        chosen = fb
                        break

            with open(path, "w") as f:
                f.write(chosen)
            success = True
        except PermissionError:
            print(
                f"[AMD Tweaker] Permission denied writing {path}. "
                "Try running as root or via polkit.",
                file=sys.stderr,
            )
        except OSError as e:
            print(f"[AMD Tweaker] Error writing {path}: {e}", file=sys.stderr)

    if success:
        print(f"[AMD Tweaker] CPU power set to: {level} (governor: {governor})")
    return success


def get_cpu_power() -> str:
    """
    Read the current CPU governor and map back to friendly name.
    Falls back to "balanced".
    """
    paths = _cpu_policy_paths()
    if not paths:
        return "balanced"
    try:
        with open(paths[0], "r") as f:
            governor = f.read().strip()
        reverse = {v: k for k, v in CPU_GOVERNORS.items()}
        return reverse.get(governor, "balanced")
    except OSError:
        return "balanced"


# ---------------------------------------------------------------------------
# Convenience: apply a full profile dict
# ---------------------------------------------------------------------------

def apply_profile(profile: dict) -> None:
    """Apply gpu_power and cpu_power from a profile dict."""
    set_gpu_power(profile.get("gpu_power", "balanced"))
    set_cpu_power(profile.get("cpu_power", "balanced"))


def current_state() -> dict:
    """Return the current GPU and CPU power state as a dict."""
    return {
        "gpu_power": get_gpu_power(),
        "cpu_power": get_cpu_power(),
    }
