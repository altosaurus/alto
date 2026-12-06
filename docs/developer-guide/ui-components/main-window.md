---
title: MainWindow
parent: ui-components
order: 1
permalink: /developer-guide/ui-components/main-window/
---
`MainWindow` is the Qt window that holds Alto’s toolbar and workspace. During startup, `main()` resolves a profile, creates a `Learner` with that profile and its database, and passes an `AppSession` containing the learner to the window. When you see `self.learner` in `main_window.py`, you are reading a property that returns `self.session.learner`. This is how the catalog gets the active learner whose due counts it displays.

:::{seealso}
- [MainWindow API]({{ '/api/alto.ui.main_window/class-mainwindow/' | relative_url }})
- [Application launch]({{ '/developer-guide/application-launch/' | relative_url }})
:::

## Workspace construction

Start in `MainWindow.__init__()`. The window attaches to its session with `session.attach_window(self)`. The session connects its signals to the window’s profile and restart error handlers. The window also supplies commands to `SettingsSession` and `WindowZoom`, which connect their signals in their constructors. After restoring the saved geometry, `_build_contents()` assembles three objects. Their construction order explains how a control created in one place can act on a page managed elsewhere.

| Object | Responsibility | Example |
| --- | --- | --- |
| `self.browser` (`WorkspaceBrowser`) | Builds the catalog, sidebar lists, and page stack. | Its catalog creates the Exercises/Lessons switch. |
| `self.top_bar` (`TopBar`) | Places the toolbar controls and connects menu actions to window commands. | It receives the catalog’s switch and places it in the toolbar. It connects the Settings action to `window.open_settings`. |
| `self.navigation` (`WorkspaceNavigation`) | Connects requests from the browser and toolbar to the pages they affect. | It connects the toolbar’s `search_changed` signal to the catalog’s `set_search()`. |

The window places the toolbar layout above the browser’s splitter in a central widget. The splitter gets the extra height when the window grows. Once both are in place, `window_zoom.attach()` pairs the splitter with the toolbar’s zoom indicator, and `navigation.refresh()` synchronizes the controls with the initial page. The Quickstart labels each of these regions on a screenshot.

:::{seealso}
- [Main window anatomy]({{ '/developer-guide/main-window/#the-contents' | relative_url }})
:::

### Component diagrams

{% include main-window-diagrams.html %}

For the objects that survive a rebuild, the [UI controllers guide]({{ '/developer-guide/ui-controllers/' | relative_url }}) traces zoom, settings, and application session behavior.

## Profile changes

Suppose Ada is practicing and chooses Ben in the profile menu. The window participates twice in that switch.

1. **The menu command.** `MainWindow.open_profile_picker()` opens the picker with Ada preselected. When it receives Ben, it calls `self.session.switch_profile(chosen)`. The session updates the learner, remembers Ben’s ID, and emits `profile_changed`.
2. **The window update.** `MainWindow.show_active_profile()` receives Ben through that signal. It closes any open Settings dialog, refreshes the catalog counts, puts Ben’s name in the menu, and asks navigation to clear Ada’s activity pages and show the catalog.

If the menu shows Ben but the catalog count looks wrong, start at `self.browser.home.refresh_counts()` in the second step. If the picker closes and the menu still shows Ada, first inspect `chosen` in the first step. Canceling or choosing Ada again keeps the current activity open.

:::{seealso}
- [Profile switch walkthrough]({{ '/developer-guide/ui-components/profile-dialog/#profile-switch-walkthrough' | relative_url }})
- [AppSession API]({{ '/api/alto.application/class-appsession/' | relative_url }})
:::

## Workspace rebuilds

Changing the theme while an exercise’s settings pane is open illustrates what a rebuild preserves. `MainWindow.rebuild()` captures a `WorkspaceSnapshot` from navigation. The snapshot records the exercise class, whether its settings pane is open, the selected settings page, and its scroll position. The window removes its old shortcut actions, calls `_build_contents()` to install replacement controls, and restores the snapshot into the new navigation object. The same window and application session serve the rebuilt workspace.

:::{seealso}
- [WorkspaceSnapshot API]({{ '/api/alto.ui.shell.workspace_snapshot/class-workspacesnapshot/' | relative_url }})
:::

**Restore defaults** follows a different path through the same code. `_reset_layout()` calls `_replace_layout(None)`, which starts on the catalog and applies the default window size. To trace both paths in the test suite, see `test_theme_changes_preserve_the_exercise_settings_pane` and `test_restoring_defaults_replaces_the_workspace_with_the_catalog` in `tests/test_main_window.py`.
