---
title: ProfileDialog
parent: ui-components
order: 0
permalink: /developer-guide/ui-components/profile-dialog/
---
`ProfileDialog` is the modal Qt dialog that asks who is practicing. It appears as **Welcome** when the database has no profiles and as **Profile** when there are names to choose from. Both forms give the caller the same result. After the dialog is accepted, its `chosen` attribute holds a `Profile` with a database ID and a name.

:::{seealso}
- [ProfileDialog API]({{ '/api/alto.ui.tools.profile_dialog/class-profiledialog/' | relative_url }})
:::

## Profile creation

The `name_field` text box accepts up to 40 characters. Pressing Return in that field, clicking **Create profile** on first launch, or clicking **Add** in the chooser all call `_create()`. That method passes the text to `Database.add_profile()`, which normalizes whitespace, inserts the row, and returns the new profile. The dialog assigns it to `chosen` and calls `accept()`. Adding a name in the chooser therefore selects it immediately.

:::{seealso}
- [Database API]({{ '/api/alto.learning.database/class-database/' | relative_url }})
:::

To trace a validation failure, try adding `ada` when **Ada** already exists. The database raises `ValueError` for the duplicate. The dialog displays the exception message below the field and stays open so the learner can edit the name. A blank name follows the same path.

{% include component-shot.html screen="profile-create" width=380 height=200 alt="Welcome dialog with the name field beside the Create profile button." %}

## Existing profiles

The constructor reads `db.profiles()` once. It uses the returned list to choose the layout and passes it to `_populate_profiles()` when it contains profiles. That method fills `profile_list` in the case-insensitive name order supplied by the database. Each `QListWidgetItem` shows the name and stores the full `Profile` in `Qt.ItemDataRole.UserRole`. If the caller passes `current`, the dialog matches its ID to preselect the row. If there is no match, the first row is selected.

Highlighting a row lets the learner review the choice. Double-clicking it or clicking **Use selected profile** calls `_use_selected()`, which reads the stored object into `chosen` and accepts the dialog. Pressing Return **in the name field** still invokes profile creation, even while a saved profile is highlighted.

{% include component-shot.html screen="profile-picker" width=380 height=380 alt="Profile chooser with a saved profile selected and a separate field for adding a new name." %}

## Startup and profile switching

Both entry points call `prompt_for_profile()` when they need a choice. It returns the selected or newly created profile on acceptance, including the current profile if the learner selects it again. Canceling returns `None`.

| Entry point | When the dialog opens | How the caller uses the result |
|---|---|---|
| Application launch | `main()` calls `automatic_startup_profile(db)`. A remembered match or a sole profile opens directly. Otherwise, `main()` opens the picker. | `main()` remembers an accepted choice. Closing the dialog ends startup before the main window opens. |
| Main window’s profile menu | `MainWindow.open_profile_picker()` opens the chooser with the active learner’s database and current profile. | A different accepted profile goes to `AppSession.switch_profile()`, which updates the learner, remembers the choice, and emits `profile_changed`. Canceling or confirming the current profile keeps the current practice session. |

### Profile switch walkthrough

Follow Ben’s profile from the selected list item to the active learner. At step 7 the window has received Ben and Ada is still practicing. At step 9, `learner.set_profile(Ben)` activates Ben’s practice schedule.

{% include profile-walkthrough.html %}

[Open the numbered overview as an image]({{ '/assets/img/profile-switch-overview.svg' | relative_url }}).

To debug an incorrect switch, inspect `dialog.chosen.id` after `exec()` returns, then follow that ID into `AppSession.switch_profile()`. The dialog interactions are covered in `tests/test_dialogs.py`, automatic selection in `tests/test_application.py`, and the launch and menu paths in `tests/test_main_window.py`.

:::{seealso}
- [Startup selection]({{ '/api/alto.application/function-automatic_startup_profile/' | relative_url }})
- [Shared picker]({{ '/api/alto.ui.tools.profile_dialog/function-prompt_for_profile/' | relative_url }})
- [AppSession API]({{ '/api/alto.application/class-appsession/' | relative_url }})
:::
