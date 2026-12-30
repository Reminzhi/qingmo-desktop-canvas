# QingMo Desktop Canvas 1.3.1

## Fixes

- Fixed wheel-follow ink disappearing after annotations were scrolled beyond the physical screen and then scrolled back.
- Moved the bitmap cache to canvas/world coordinates so off-screen content is clipped only during display, not deleted from storage.
- Added non-destructive cache expansion when writing outside the currently cached canvas region.
- Kept eraser masks in world coordinates, including rectangle erase after wheel translation.

## Verification

- 23 automated tests pass, including scrolling more than one screen away and back.
- Real mouse-wheel testing moved ink 990 logical pixels and restored it after scrolling back.

