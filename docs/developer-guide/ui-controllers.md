---
title: UI controllers
nav_group: Developer Guide
nav_order: 9.56
children: ui-controllers
permalink: /developer-guide/ui-controllers/
---
Three objects help `MainWindow` respond to user actions across workspace rebuilds. The window owns its zoom and settings controllers. At normal startup the application supplies the session that holds the learner and shared resources. The [MainWindow component diagrams]({{ '/developer-guide/ui-components/main-window/#component-diagrams' | relative_url }}) show where all three fit.

| Class | Window field | Start here to trace |
| --- | --- | --- |
| [AppSession]({{ '/developer-guide/ui-controllers/app-session/' | relative_url }}) | `self.session` | Switching the active learner’s profile and releasing shared resources when Alto quits. |
| [WindowZoom]({{ '/developer-guide/ui-controllers/window-zoom/' | relative_url }}) | `self.window_zoom` | A zoom shortcut, the percentage indicator, and the resulting workspace rebuild. |
| [SettingsSession]({{ '/developer-guide/ui-controllers/settings-session/' | relative_url }}) | `self.preferences` | Opening Settings and applying a change to the window. |
