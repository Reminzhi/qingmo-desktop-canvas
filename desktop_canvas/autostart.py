"""Per-user Windows startup registration."""

from __future__ import annotations

import os
import sys
import winreg
from pathlib import Path

from .i18n import tr


RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "QingMoDesktopCanvas"


def _launch_command() -> str:
    if getattr(sys, "frozen", False):
        executable = Path(sys.executable).resolve()
        return f'"{executable}" --startup'
    python_executable = Path(sys.executable).resolve()
    pythonw = python_executable.with_name("pythonw.exe")
    if pythonw.exists():
        python_executable = pythonw
    entry = Path(__file__).resolve().parent.parent / "main.py"
    return f'"{python_executable}" "{entry}" --startup'


def is_auto_start_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, VALUE_NAME)
        return True
    except (FileNotFoundError, OSError):
        return False


def set_auto_start(enabled: bool) -> tuple[bool, str]:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, _launch_command())
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
        return True, ""
    except OSError as exc:
        action = tr("autostart.enable") if enabled else tr("autostart.disable")
        return False, tr("autostart.failed", action=action, error=exc)

