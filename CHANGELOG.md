# Changelog

## 1.3.1

- Changed the bitmap cache to canvas/world coordinates, so ink scrolled beyond the screen is never cropped and returns intact when scrolling back.
- Expanded the cache non-destructively when new writing occurs outside the current cached region.
- Kept rectangle erase masks in the same world coordinate system and verified selection erase after wheel translation.
- Added regression coverage for scrolling more than one screen away and back without losing original ink.

## 1.3.0

- Added an optional **Move canvas ink with mouse-wheel scrolling** setting so existing annotations follow scrolled browser, document, and PDF content.
- Implemented wheel-follow as an O(1) bitmap-cache translation without rebuilding accumulated strokes.
- Added settings persistence, bilingual labels, and regression coverage for wheel translation and drawing after translation.

## 1.2.7

- Added a second centered smoothing pass for small characters and letters without adding causal input lag.
- Reintroduced natural calligraphic width using downward, horizontal, and upward pen direction with bounded variation.
- Verified rectangle-erase activation and drag with 200 preloaded strokes using real mouse input; the cache was not rebuilt during activation.

## 1.2.6

- Fixed live strokes to render from `live_path`, so ink appears immediately while the mouse is moving instead of waiting for mouse release.
- Kept live and completed strokes on the same round-cap quadratic pen path for consistent shape before and after release.

## 1.2.5

- Switched live and completed ink to one shared round-cap, round-join quadratic pen path, removing joint bulges and visual pops between live and finalized strokes.
- Versioned erase masks by stroke order so ink written after an erase is no longer hidden by older masks.
- Verified right-drag erase/rewrite and toolbar rectangle erase with real mouse interaction.

## 1.2.4

- Replaced expensive per-stroke path subtraction during rectangle erasing with a fast non-destructive raster mask.
- Kept partial and right-drag erasing non-destructive as well, improving reliability with accumulated handwriting.
- Corrected ribbon/cap winding so rounded stroke endpoints no longer contain tiny cancellation holes.

## 1.2.3

- Replaced per-sample circles and segmented quads with one continuous variable-width boundary ribbon, removing bumps at curved joints.
- Softened speed-based width variation for smoother turns.
- Made release packaging delete previous executable versions automatically when they are not locked by a running process.

## 1.2.2

- Trimmed tiny mouse-lift reversals so straight strokes no longer finish with an unwanted hook.
- Added a toolbar rectangle-erase tool that removes ink inside any dragged screen region with undo and redo support.

## 1.2.1

- Cached completed strokes as a device-resolution bitmap so live drawing no longer redraws all previous handwriting on every mouse move.
- Limited live repaints to the area around the newest stroke segment.
- Added regression coverage for incremental cache updates with accumulated strokes.

## 1.2.0

- Added Simplified Chinese and English display languages, selectable in Settings.
- Added bilingual documentation and GitHub publishing materials.

## 1.1.3

- Removed causal ink lag so the rendered tip follows the latest mouse position.
- Switched to centered curve smoothing and lightweight live stroke rendering.

## 1.1.2

- Improved corners for handwritten digits, Latin letters, and Chinese characters.
- Reduced the brush cursor and eraser circles.

## 1.1.1

- Changed wheel forwarding to temporary native pass-through so browsers and PDF viewers receive normal wheel input.

## 1.1.0

- Added scroll-through while drawing.
- Added right-click whole-stroke deletion and right-drag erasing.
- Reworked brush width, taper behavior, and smoothing.

## 1.0.0

- Initial transparent always-on-top canvas, configurable shortcuts, system tray, startup option, and Windows executable.

