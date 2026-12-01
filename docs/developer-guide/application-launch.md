---
title: Application launch
parent: developer-guide
order: 1
permalink: /developer-guide/application-launch/
---
The first window you see depends on who has used Alto before. On a new installation, Alto asks for a name. On the next launch, it can open directly to the exercise catalog. To see where those paths diverge, open `alto/__main__.py` in your editor and follow one launch through `main()`. [Module source on GitHub](https://github.com/altosaurus/alto/blob/{{ site.source_revision | default: 'main' }}/alto/__main__.py)

## A first run from the terminal

From the repository root, with Alto’s Python environment active, run these commands in a Linux shell. Keep the terminal open for the second launch later in the tutorial.

```bash
practice_dir=$(mktemp -d)
ALTO_HOME="$practice_dir" python -m alto
```

`ALTO_HOME` gives this run its own settings and practice history. Leave the **Welcome to Alto** dialog open for a moment. Python has already executed much of `main()`, but it hasn’t reached the line that creates the main window.

## The entry point

Start reading at the *bottom* of `alto/__main__.py`. With `python -m alto`, Python finds the package’s `__main__.py` and executes it under the name `__main__`. That makes this condition true:

```python
if __name__ == "__main__":
    raise SystemExit(main())
```

Python calls `main()` first. When it returns, `SystemExit` passes its result back to the operating system as the process exit code. Importing `alto.__main__` from a test skips this block, so the test can decide when to call `main()`.

The other launchers lead to the same function. The installed `alto` command gets its entry point from `alto = "alto.__main__:main"` in `pyproject.toml`. The packaged desktop application starts in `packaging/launcher.py`, which imports and calls `main()`.

## The Qt application

At the top of `main()`, two command-line options can finish the run early. `python -m alto --version` reports the installed version. `--self-test` checks the update prerequisites and returns 0 on success or 1 on failure. Both branches return before the first Qt application object is created.

For the interactive run, follow these lines:

```python
app = QApplication(sys.argv)
app.setApplicationName("Alto")
app.setApplicationDisplayName(
    "Alto - Music Theory"
    if alto_home() is None
    else "Alto (dev) - Music Theory"
)
apply_theme(saved_theme())
```

`app` is the Qt object shared by all of Alto’s windows. Applying the theme here lets even the first profile dialog use the saved colors. The next two calls set the desktop file name and load the window icon from `alto/assets/icon.svg`. At this point Qt is configured, but Alto still needs a profile.

## The profile decision

```python
db = Database(database_path())
profile = startup_profile(db)
if profile is None:
    return 0
```

For this run, `database_path()` resolves to `data/alto.db` inside the temporary directory. `Database` opens SQLite and creates the tables for a new database. `startup_profile(db)` looks up the available profiles. An empty table leads to the welcome dialog you left open. [Database API]({{ '/api/alto.learning.database/class-database/' | relative_url }}) · [Profile selection code]({{ '/api/alto.ui.tools.profile_dialog/function-startup_profile/' | relative_url }})

{% include component-shot.html screen="profile-create" width=380 height=234 alt="The welcome dialog is waiting for a name while main is inside startup_profile." %}

Type **Ada** and select **Create profile**. `ProfileDialog` saves the name and accepts the dialog. `startup_profile()` remembers the selection and returns the profile to `main()`. Had you selected **Close**, it would have returned `None` and the `return 0` above would have ended the run.

With existing profiles, Alto first tries the remembered profile, then uses the sole profile if there is only one. When several profiles exist and there is no remembered match, the same dialog class displays a list. Its modal `exec()` processes clicks while `main()` waits for a selection.

{% include component-shot.html screen="profile-picker" width=380 height=407 alt="The returning-profile version of ProfileDialog, with a list and a Use selected profile button." %}

## Construction of the main window

```python
learner = Learner(db, profile=profile)
session = AppSession(
    learner,
    midi_input=MidiInput(app) if sys.platform.startswith("linux") else None,
    parent=app,
)
app.aboutToQuit.connect(session.shutdown)
window = MainWindow(session)
```

The first line pairs Ada’s profile with the open database. An exercise can now ask the learner for a question or record an answer against that profile. The `AppSession` in `alto/application.py` holds what outlives any window: the learner, the MIDI listener on Linux, the Anki Exporter's process, and the running process. It switches profiles, reopens the remembered profile after a backup is imported, and restarts Alto. Its `settings_restored` signal tells the listener to reread the saved keyboard, and `shutdown()` disconnects the listener and closes the exporter when the application quits. The window displays the session and redraws itself from the session's signals. To find the code behind the screen you now see, step into `MainWindow.__init__()` in `alto/ui/main_window.py`. It connects to the session, sets the starting size, restores saved window geometry if available, and calls `_build_contents()`. [Learner API]({{ '/api/alto.learning.learner/class-learner/' | relative_url }}) · [AppSession API]({{ '/api/alto.application/class-appsession/' | relative_url }}) · [MainWindow API]({{ '/api/alto.ui.main_window/class-mainwindow/' | relative_url }})

Inside `_build_contents()`, follow `WorkspaceBrowser` into `alto/ui/shell/workspace_browser.py`. It creates a `CurrentPageStack` and adds the catalog as its first page. In the screenshot, select the **Note Identification** tile to inspect `ExerciseCard`, or select the catalog to inspect `HomePage`, which arranges those cards. `TopBar` provides the toolbar and search field.

To trace a click, open `WorkspaceNavigation.__init__()` in `alto/ui/shell/workspace_navigation.py` and find these connections.

```python
self.home.exercise_chosen.connect(self.open_exercise)
self.home.lesson_chosen.connect(self.open_lessons)
self.home.resume_button.clicked.connect(self._back_from_topbar)
```

{% include component-shot.html screen="home" width=1100 height=720 alt="The initial exercise catalog with clickable regions for the toolbar switch, search field, tile, and catalog." %}

## The event loop and the first click

Back in `__main__.py`, `main()` shows the window and then runs the event loop:

```python
window.show()
...
return app.exec()
```

`window.show()` makes the constructed window visible. `app.exec()` runs Qt’s main event loop, which delivers input and paint events. `main()` stays at that call while you use Alto.

In the running app, click **Note Identification**. The catalog emits `exercise_chosen` with the exercise class. The catalog connection sends it to `WorkspaceNavigation.open_exercise()`, which opens an `ExercisePage` in the stack. The page creates the controller for the active learner. The controller connects its question and grading updates to the display. The toolbar stays in place as the catalog gives way to the staff and answer buttons. [ExerciseView API]({{ '/api/alto.ui.practice.exercise_view/class-exerciseview/' | relative_url }})

{% include component-shot.html screen="note-identification" width=1100 height=720 highlight="ExerciseView" alt="ExerciseView is outlined on the right below the toolbar. It contains the score counter, staff, and answer buttons. The exercise list is on the left." %}

Close the window. Qt’s event loop returns, and its exit code travels back through `main()` to the terminal. In the same shell, run `ALTO_HOME="$practice_dir" python -m alto` again. This time you should go straight to the catalog. To watch the difference in a debugger, set a breakpoint on `profile = startup_profile(db)` and step over it. On the second launch, the call returns Ada’s profile without waiting for a dialog.
