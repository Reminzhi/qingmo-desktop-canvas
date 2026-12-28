# QingMo Desktop Canvas 1.3.0

## Highlights

- Added **Move canvas ink with mouse-wheel scrolling** under Settings.
- When enabled, existing ink translates with the underlying page as the mouse wheel scrolls, so annotations stay aligned with the content being viewed.
- Wheel-follow uses the Windows wheel-line setting and updates the cached bitmap without rebuilding all strokes.
- Added regression coverage for wheel translation, cache behavior, settings persistence, and drawing after the canvas has moved.

## Notes

- The option is off by default and can be toggled while the app is running.
- Exact scroll step sizes vary slightly by browser and PDF viewer.
- Live and completed handwriting use a shared round pen path; erasing supports undo/redo and can be rewritten immediately.

## Requirements

- Windows 10 or Windows 11, x64.

