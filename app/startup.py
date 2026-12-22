"""Opt-in Windows startup helper (HKCU Run registry key; zero admin rights needed)."""

from __future__ import annotations

import sys
from pathlib import Path

from app.config import BASE_DIR

RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_REG_NAME = "TTD300DarshanAssistant"


def _launch_command() -> str:
    python_exe = Path(sys.executable)
    pythonw = python_exe.with_name("pythonw.exe")
    exe = pythonw if pythonw.exists() else python_exe
    script = BASE_DIR / "main.py"
    return f'"{exe}" "{script}"'


def is_startup_enabled() -> bool:
    """Return True if the app is registered to launch on Windows sign-in."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, APP_REG_NAME)
            return bool(val)
    except OSError:
        return False


def set_startup_enabled(enabled: bool) -> tuple[bool, str]:
    """Enable or disable Windows sign-in launch only when explicitly requested by the user."""
    if sys.platform != "win32":
        return False, "Windows startup registration is only available on Windows."
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                cmd = _launch_command()
                winreg.SetValueEx(key, APP_REG_NAME, 0, winreg.REG_SZ, cmd)
                return True, "Enabled launch on Windows startup (you can turn this off anytime)."
            try:
                winreg.DeleteValue(key, APP_REG_NAME)
            except FileNotFoundError:
                pass
            return True, "Disabled launch on Windows startup."
    except OSError as exc:
        return False, f"Unable to update Windows startup setting ({exc})."
