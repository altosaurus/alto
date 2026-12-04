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

## Timer settings

`ZOOM_SETTLE_MS` (120 ms) controls how long the preview waits before applying the new layout. `ZOOM_INDICATOR_MS` (1,200 ms) controls how long the percentage label stays visible. If the layout zooms correctly but the percentage disappears too soon, follow the indicator timer to `_hide_indicator()`.
