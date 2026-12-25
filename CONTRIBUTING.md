# Contributing

Thank you for improving QingMo Desktop Canvas.

## Development setup

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Run the source version with `python main.py` or `启动桌面画布.bat`.

## Pull requests

- Keep changes focused and compatible with Windows 10/11.
- Add or update a test when behavior changes.
- Do not commit `dist/`, `build/`, caches, user settings, logs, or personal screenshots.
- Describe the user-visible behavior and the checks you ran.
- Use `tools/` or `build_exe.ps1` for packaging changes.

Tests must use isolated Qt events and must not move the real mouse, inject global keyboard shortcuts, or take over the contributor's foreground windows.

