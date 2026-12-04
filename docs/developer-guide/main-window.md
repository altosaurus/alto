---
title: Main window
parent: developer-guide
order: 1.5
permalink: /developer-guide/main-window/
---
`MainWindow` in `alto/ui/main_window.py` draws what you see after the profile is chosen: the toolbar, the navigation lists and the pages. It does not own the data behind them. The application's `AppSession` holds the learner, the MIDI listener, the Anki Exporter's process and the running process, and the window redraws itself from the session's signals. Keep Alto running from the [Application launch]({{ '/developer-guide/application-launch/' | relative_url }}) walkthrough and open `alto/ui/main_window.py` beside it.

:::{seealso}
- [MainWindow API]({{ '/api/alto.ui.main_window/class-mainwindow/' | relative_url }})
- [AppSession API]({{ '/api/alto.application/class-appsession/' | relative_url }})
:::

## Construction

In `MainWindow.__init__()`, follow the handlers passed to the application session, settings, and zoom components. These connections last for the lifetime of the window.

- **Session.** The window passes its profile update and restart error handlers in the `AppSession.for_window()` call that assigns `self.session`. When `main()` supplies a session, that call connects the handlers to the running session. Otherwise, it creates a window-owned session with both handlers as constructor arguments.
- **Settings.** `MainWindow` passes its scheduler, layout reset, and rebuild handlers to `SettingsSession`. The settings constructor connects those handlers to its signals. It also connects theme selection to the session exporter so its window follows the chosen theme.

  :::{seealso}
  - [SettingsSession API]({{ '/api/alto.ui.preferences.settings_flow/class-settingssession/' | relative_url }})
  :::

- **Zoom.** The window calls `zoom.load()` before constructing `WindowZoom` so the zoom controller starts with the saved scale. The window passes `self.rebuild` as a command. `WindowZoom.__init__()` connects it to `rebuild_requested`.

  :::{seealso}
  - [WindowZoom API]({{ '/api/alto.ui.shell.window_zoom/class-windowzoom/' | relative_url }})
  :::

The constructor then sets the title, calls `_restore_geometry()` to apply the saved size and position or the first-launch default, and calls `_build_contents()` to install the toolbar and workspace.

## The contents

`_build_contents()` makes everything inside the window. The screenshot shows the window with the exercise list open and no exercise chosen yet. Select a number to open the API reference for the class behind it.

{% include component-shot.html screen="main-window-anatomy" width=1100 height=720 alt="The main window with the exercise list on the left, the empty page asking you to select an exercise, the toolbar along the top, and the search field above the list." %}

The method starts with `WorkspaceBrowser` in `alto/ui/shell/workspace_browser.py`, which makes the first three components. It is a `QObject` that exposes selections and layout changes as signals. The window keeps it as `self.browser` and reaches its widgets through it, as in `self.browser.stack`; the toolbar is kept the same way, as `self.top_bar`, and the menu is reached through it, as `self.top_bar.menu_button`.

:::{seealso}
- [WorkspaceBrowser API]({{ '/api/alto.ui.shell.workspace_browser/class-workspacebrowser/' | relative_url }})
:::

1. **Exercise list.** `WorkspaceBrowser` creates a `QListWidget` and fills it from the catalog's cards. It adds a heading row whenever the category changes, colored with the window's palette, then one row per exercise with its name, its description as a tooltip, and the icon from its tile. The lesson list, `LessonNav`, is made beside it, and both go in a `QStackedWidget`. The browser connects the page stack's `currentChanged` signal to `show_nav()`, which shows the list that matches the Exercises/Lessons switch, and the catalog's `filters_changed` signal to `filter_navigation()`. The default sidebar width fits the widest row of either list.
2. **Page stack.** A `CurrentPageStack` in a scroll area holds the pages. It takes the height of the page showing, so an exercise kept in the background doesn't make the catalog taller. Its first page is the catalog, a `HomePage` with a tile per exercise and lesson, which gets the learner for its due counts. Its second page is the one shown here, a label saying "Select an exercise to begin." or "Select a lesson to begin.". The browser also connects `currentChanged` to `HomePage.page_changed()`, which animates the tiles when you return to them. `WorkspaceNavigation` adds exercise, lesson, statistics and database pages to this stack later.
3. **Sidebar splitter.** A `SidebarSplitter` holds the lists beside the page stack. It handles dragging the divider, collapsing and sliding the pane, and remembering its width. The window places it below the toolbar and gives it to `WindowZoom` for the zoom preview. The browser forwards splitter changes through `sidebar_changed` so navigation can update the pane button.

Next the window creates its toolbar.

4. **Application menu.** `AppMenuButton` in `alto/ui/shell/app_menu.py` builds the menu. `TopBar` creates it at the left end of the toolbar, and connects its actions to the window methods that handle commands such as opening Settings and switching profiles. `set_profile()` puts the profile's name on its first item. The toolbar also registers the Settings, Restart and Quit actions on the window, so their shortcuts work anywhere in the window.
5. **Exercise and lesson switch.** The catalog makes this `SegmentedControl`, because choosing Exercises or Lessons changes its tiles. `TopBar` only places it. After each page change, navigation calls `TopBar.update_navigation()`, which highlights the current section here and on the other toolbar buttons.

`TopBar` in `alto/ui/shell/top_bar.py` is a grid layout, not a widget. It creates the menu button and the rest of the toolbar, and places the switch, the Back button and the category filter it receives from the catalog.

:::{seealso}
- [TopBar API]({{ '/api/alto.ui.shell.top_bar/class-topbar/' | relative_url }})
:::

6. **Navigation pane and tiles buttons.** The pane button is a `SidebarToggle` that opens or closes the list beside an activity. The tiles button switches between the catalog and the workspace without closing the activity. The toolbar emits `pane_requested` and `tiles_requested`. Navigation handles them in `toggle_navigation()` and `_toggle_tiles_workspace()`.
7. **Title.** A label that starts as "Alto - Music Theory". `WorkspaceNavigation` changes it to the name of the open exercise, lesson or page.
8. **Glossary, statistics and database buttons.** The toolbar emits a request for each button. Navigation handles the requests in `open_glossary()`, `open_stats()` and `open_database()`, which show those pages over the current one. Without a profile, `TopBar` hides the statistics and database buttons, since there is no history to show.
9. **Search field.** Its width starts at the sidebar's remembered width, so it lines up with the list. `WorkspaceNavigation` connects the toolbar's `search_changed` signal to `HomePage.set_search()`, which filters the tiles. The tiles' `filters_changed` signal then calls `WorkspaceBrowser.filter_navigation()`, which hides list rows that don't match, along with category headings left with no rows.
10. **Category filter.** The catalog makes this button and the filter sidebar it opens, a tree of categories to check. `TopBar` places the button at the end of the search row. Checking categories filters the tiles, and `filters_changed` filters the list the same way as the search field.

The toolbar also holds parts not shown here: the zoom percentage while you zoom, the shuffle button on the exercise catalog, and **← Back**, shown on the catalog while an activity is kept and over the statistics, database and glossary pages. The window creates `WorkspaceNavigation`, which connects the toolbar and browser signals and creates `ExerciseShuffle`. The window then places the toolbar above the splitter in a vertical layout and installs their container as its central widget. With the controls in place, it attaches the zoom preview and refreshes navigation for the initial page.

:::{seealso}
- [WorkspaceNavigation API]({{ '/api/alto.ui.shell.workspace_navigation/class-workspacenavigation/' | relative_url }})
:::

## Rebuilding

A new theme, a new zoom level or **Restore defaults** changes colors and sizes that the widgets fixed when they were made. The window keeps itself and its setup, and replaces only its contents: `rebuild()` records the open pages and selections in a `WorkspaceSnapshot`, calls `_build_contents()` again and restores the snapshot. Restore defaults skips the snapshot and returns to the catalog at the default size.

:::{seealso}
- [WorkspaceSnapshot API]({{ '/api/alto.ui.shell.workspace_snapshot/class-workspacesnapshot/' | relative_url }})
:::

## The first click

The click follows the `exercise_chosen` connection you found in `WorkspaceNavigation.__init__()` during the launch walkthrough.

In the running app, click **Note Identification**. The catalog emits `exercise_chosen` with the exercise class. The browser forwards the selection to `WorkspaceNavigation.open_exercise()`, which opens an `ExercisePage` in the stack. The page creates the controller for the active learner. The controller connects its question and grading updates to the display. The toolbar stays in place as the catalog gives way to the staff and answer buttons.

:::{seealso}
- [ExerciseView API]({{ '/api/alto.ui.practice.exercise_view/class-exerciseview/' | relative_url }})
:::

{% include component-shot.html screen="note-identification" width=1100 height=720 highlight="ExerciseView" alt="ExerciseView is outlined on the right below the toolbar. It contains the score counter, staff, and answer buttons. The exercise list is on the left." %}

Close the window. Qt’s event loop returns, and its exit code travels back through `main()` to the terminal. In the same shell, run `ALTO_HOME="$practice_dir" python -m alto` again. This time you should go straight to the catalog. To watch the difference in a debugger, set a breakpoint on `profile = automatic_startup_profile(db)` and step over it. On the second launch, the call returns Ada’s profile without waiting for a dialog.
