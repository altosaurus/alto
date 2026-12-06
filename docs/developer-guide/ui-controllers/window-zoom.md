---
title: WindowZoom
parent: ui-controllers
order: 1
permalink: /developer-guide/ui-controllers/window-zoom/
---
`WindowZoom` coordinates a window’s zoom shortcuts, workspace preview, and toolbar percentage label. `MainWindow` creates it once and passes `self.rebuild` as the handler for `rebuild_requested`. The shortcuts and timers therefore survive when the window replaces its contents.

:::{seealso}
- [WindowZoom API]({{ '/api/alto.ui.shell.window_zoom/class-windowzoom/' | relative_url }})
:::

## From shortcut to rebuild

1. A **Zoom In** shortcut calls `zoom.step(1)`. When the zoom percentage changes, `_zoom_changed()` updates the toolbar label. If the window is visible, it scales a captured frame of the workspace to preview the requested size.
2. The settle timer gives repeated zoom inputs time to arrive. After it expires, `_apply_zoom()` stops the preview and emits `rebuild_requested` if the requested percentage differs from the current layout.
3. As the window builds its replacement workspace, it calls `window_zoom.attach()` with the new splitter and percentage label. Subsequent zoom input now targets those controls.

   :::{seealso}
   - [MainWindow workspace rebuilds]({{ '/developer-guide/ui-components/main-window/#workspace-rebuilds' | relative_url }})
   :::

## Zoom timers

Both timers fire once. Starting either timer again restarts its countdown.

- **Workspace rebuild.** Each zoom change restarts `_settle_timer`, as does the preview when it captures its first frame. If you zoom from 100% through 110% to 125% in quick succession, the preview responds to each change. After a pause of `ZOOM_SETTLE_MS` (120 ms), `_apply_zoom()` requests one rebuild at 125%. If you return to 100% before the timer fires, it clears the preview and keeps the existing layout.
- **Toolbar percentage.** Each zoom change shows the percentage and restarts `_indicator_timer`. A zoom rebuild restarts it again so the final percentage stays visible in the new toolbar for `ZOOM_INDICATOR_MS` (1.2 seconds). When it fires, `_hide_indicator()` hides the label.
