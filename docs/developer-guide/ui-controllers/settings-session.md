---
title: SettingsSession
parent: ui-controllers
order: 2
permalink: /developer-guide/ui-controllers/settings-session/
---
`SettingsSession` manages the settings dialog for one main window. `MainWindow` keeps the controller in `self.preferences`. Its `dialog` field holds the open `AppSettingsDialog` or `None`.

:::{seealso}
- [SettingsSession API]({{ '/api/alto.ui.preferences.settings_flow/class-settingssession/' | relative_url }})
:::

## Opening Settings

The toolbar’s **Settings** action calls `MainWindow.open_settings()`, which delegates to `self.preferences.open()`. On the first call, the controller creates a dialog with the learner and MIDI input from `AppSession`, connects its signals, and calls `show()`. The main window remains usable. Choosing **Settings** again raises and activates the same dialog.

:::{seealso}
- [Settings flow diagram]({{ '/developer-guide/ui-components/main-window/#component-diagrams' | relative_url }})
:::

## Settings changes

| Event | Controller response |
| --- | --- |
| The learner changes the scheduler. | Forwards `scheduler_changed` to the window so it can refresh practice data. |
| The dialog closes. | Clears `self.dialog`. If the theme or exercise range changed, requests a workspace rebuild that preserves navigation. The next **Settings** command creates a fresh dialog. |
| The learner restores defaults. | Calls `AppSession.restore_defaults()`, applies the system theme, and emits `defaults_restored`. The window responds by resetting its layout to the catalog. |
