# QingMo Desktop Canvas

[简体中文](README.md) | **English**

A transparent, always-on-top drawing layer for Windows. Draw over a browser, PDF, slide deck, or video without moving to another screen or whiteboard. The content underneath stays visible, keeps its focus, and can continue playing or scrolling.

## Features

- Transparent, click-through overlay with a separate movable toolbar.
- Low-latency ink designed for Chinese characters, digits, and Latin letters.
- Immediate round-cap quadratic live ink; completed strokes use two centered smoothing passes and directional pen pressure—heavier downstrokes, lighter upstrokes, medium horizontal strokes—plus tiny release-hook cleanup.
- Scroll the underlying page with the wheel while remaining in drawing mode.
- Enable **Move canvas ink with mouse-wheel scrolling** in Settings to translate existing marks with the scrolled page so annotations follow the content; disable it to keep ink fixed on screen.
- Ink is cached in canvas coordinates, so marks that scroll beyond the screen are restored intact when scrolling back.
- Right-click a stroke to delete the whole stroke; hold the right button and drag to erase part of it. Ink can immediately be written back over an erased area.
- Use the toolbar's **Erase selection** tool and drag a rectangle to remove every ink pixel inside the selected area; the operation is undoable and redoable.
- Undo and redo for drawing, clearing, and partial erasing.
- Five presets, custom color, four pen widths, and a compact cursor ring.
- Configurable global shortcuts for showing the canvas and switching between drawing and browse-through modes.
- System tray controls and optional background startup with Windows.
- Simplified Chinese and English interface languages.

## Download and run

Windows 10/11 x64 is required. Download the executable from the repository's **Releases** page. Maintainers can also build it locally after installing `requirements-dev.txt`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build_exe.ps1
```

The executable is written to `dist/`.

To run from source:

```powershell
python -m pip install -r requirements.txt
python main.py
```

## Usage

- `Ctrl + Alt + D` shows or hides the canvas.
- `Ctrl + Alt + B` switches between drawing and browse-through modes.
- In drawing mode, the left mouse button writes, the wheel scrolls the content below, a right click deletes one stroke, and a right-button drag erases locally.
- In browse-through mode, clicks and scrolling go to the content below while the ink stays on screen.
- Open the toolbar gear to record new shortcuts, choose the display language, or enable background startup.
- Wheel-follow mode uses the Windows wheel-line setting to estimate the scroll distance. Exact pixel steps can differ slightly between browsers and PDF readers.
- Quit the application from the system tray menu.

The canvas is a screen annotation layer. Ink is not attached to scrolled content and is not saved as an image. Exclusive fullscreen games, the Windows lock screen, and UAC secure desktop do not show ordinary desktop overlays.

## Development

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

See [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

## Privacy and licensing

- [Privacy](PRIVACY.md): local-only processing, no telemetry or network calls.
- [Third-party notices](THIRD_PARTY_NOTICES.md): PySide6/Qt, PyInstaller, Pillow, and pytest.
- Project source: [MIT License](LICENSE).

## Preview

![Smoothing demonstration](docs/smoothing_demo.png)

![Handwriting demonstration](docs/handwriting_demo.png)

