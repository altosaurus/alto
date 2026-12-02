# Architecture

Alto is a desktop music theory trainer written in Python with PySide6 (Qt). It asks questions (name this note, read this key
signature, place this note on the staff ...), notices which ones you find hard, and asks those more often.

This page explains how the pieces fit together. For every public class and function, see the [API reference](https://altosaurus.github.io/alto/dev/api/), which is written from the docstrings. For how to
run the tests, add an exercise or an instrument, and the coding rules, see [docs/development.md](docs/development.md).

## The big idea

Four layers, with Qt kept out of everything but the top one:

```mermaid
flowchart TD
    ui["<b>alto/ui</b><br>Qt widgets, drawing, saved settings"]
    exercises["<b>alto/exercises</b><br>Exercise and Question, the exercises"]
    learning["<b>alto/learning</b><br>profiles, SQLite, scheduler, statistics"]
    theory["<b>alto/theory</b><br>notes, intervals, scales, chords"]
    settings["<b>alto/settings.py</b><br>the user's choices, as plain objects"]
    audio["<b>alto/audio.py</b><br>samples, pitch shifting, playback"]

    ui --> exercises
    ui --> learning
    ui --> settings
    ui --> audio
    exercises --> theory
    exercises --> settings
    learning --> exercises
    audio --> theory
```

| Layer | Qt? | Knows about |
|---|---|---|
| `alto/theory/` | no | nothing else |
| `alto/settings.py` | no | `theory` |
| `alto/exercises/` | no | `theory`, `settings` |
| `alto/learning/` | no | `exercises` (to store and replay `Question`s) |
| `alto/audio.py` | yes (`QSoundEffect`) | `theory` |
| `alto/updates.py` | no | nothing else |
| `alto/ui/` | yes | everything |

Nothing below `ui` imports `ui`. That is what lets the theory, the exercises and the scheduler be tested without a display,
and lets a new exercise appear in the app without any new interface code.

## Theory (`alto/theory/`)

`pitch.py` has `Note` (a letter, an accidental and an octave, so C♯ and D♭ are different notes) and `Interval`. `scales.py`
builds scales, modes, key signatures and chords from spelled intervals. Everything is plain Python and spelling is always
correct, which the exercises and the notation drawing both rely on.

## Settings (`alto/settings.py`)

One small object per exercise that has settings (`NoteNameSettings`, `KeyboardSettings`, `ConstructionSettings`,
`ArpeggioSettings`, `KeySignatureSettings`), each held as a module-level singleton: `settings.note_names`,
`settings.keyboard`, and so on. They hold only data and the rules about it, such as which clefs are active and what range
each clef allows.

Nothing in this module saves anything. Persistence lives in `alto/ui/practice/settings/exercise_settings.py`, which has a `load_*` and `save_*`
pair for each object, built on the readers in `alto/ui/store.py` (`bool_value`, `choices_value`, `keys_value` and so on). The
window calls `settings_flow.load_preferences()` to load these settings with the playback and notation preferences. Each panel saves after every edit.

## Exercises (`alto/exercises/`)

Two classes in `base.py` are the whole interface between the exercises and the rest of the app:

- **`Question`** says everything needed to show and mark one question: a prompt, the answer buttons, the notes to draw (or a
  keyboard key to highlight, or a note to place), the clef, a key signature, an explanation. It serializes with
  `to_dict`/`from_dict`, and `item_key()` gives it a stable 20-character identity, so the same question can be recognized
  when it comes around again.
- **`Exercise`** has a `name`, a `category`, a `description`, a `par_seconds` (how long a good first answer takes) and
  `generate(rng)`, which returns a `Question`. An exercise that reads settings overrides `settings_signature()`, so stored
  questions are only replayed while those settings are unchanged.

`library.py` holds the eight exercises: note names, interval names, key signatures, scale degrees, chord qualities, arpeggio
names, keyboard notes and note construction. Each is decorated with `@register`, which adds it to `REGISTRY` next to the
others of its category. The home screen and the sidebar are built from `REGISTRY`, so a new exercise shows up everywhere on
its own.

Exercises draw their questions from the current settings objects when `generate` runs. Changing a setting therefore takes
effect on the next question, with nothing to notify.

## Learning (`alto/learning/`)

This is what makes Alto adaptive. It is pure Python, and the database is the only place anything is stored.

```mermaid
flowchart LR
    pick["Learner.pick()"] -->|"10 fresh questions + ones asked before<br>under the same settings"| weights["scheduler.weight()"]
    weights -->|"drawn by weight"| asked["question shown"]
    asked --> answer["answer"]
    answer --> record["Learner.record()"]
    record -->|"one row per attempt<br>strain updated"| db[("SQLite")]
    db --> pick
```

- **`database.py`** is a SQLite store with three tables. `profiles` is a name with its own history. `attempts` has one row per
  answer given, wrong ones included, with the time it took. `items` has one row per question per profile: its `strain`, how many
  times it was seen and missed, the settings signature it was asked under, and the `Question` itself as JSON so it can be
  asked again. Deleting a profile deletes its history.
- **`scheduler.py`** turns a question's history into how soon it comes back. Each question has a *strain*, how much practice it
  needs. A wrong answer raises it, a first-try right answer lowers it, and the speed of the first answer against
  `par_seconds` moves it either way. The chance of being asked is `exp(slope * strain)`, damped for questions seen recently.
- **`learner.py`** ties a profile, the database and the scheduler together. `pick()` generates fresh questions, adds stored ones
  from the same exercise and settings signature, and draws one by weight. `record()` writes the attempt and updates the strain.
- **`stats.py`** works the numbers for the statistics screen out of the attempts: counts per period, accuracy, median time,
  the heatmap of reviews and the hardest questions.

A profile is just a name. There are no passwords and nothing leaves the machine.

## Audio (`alto/audio.py`)

Notes are played from recordings of real instruments (University of Iowa samples) in `alto/assets/samples/<instrument>/`. A
global `Sounds` object loads and caches `QSoundEffect`s on demand. Where an instrument has no recording for a note, it takes the
nearest recording and shifts the pitch (`shift_pitch`). Sustained instruments fade out as the next note begins. The piano is
the Salamander Grand Piano (`alto/assets/piano/`, a recording every minor third from A0 to C8), and notes outside that range are
synthesized in code (`synth_piano`).
`instrument_info.py` holds the facts shown about each
instrument's recordings.

## The interface (`alto/ui/`)

### Windows and screens

```mermaid
flowchart TD
    main["__main__.main()"] --> profile["automatic_startup_profile()"]
    profile -->|Remembered or sole profile| win["MainWindow"]
    profile -->|Choice needed| prompt["prompt_for_profile()"]
    prompt -->|Accepted| win
    win --> browser["WorkspaceBrowser"]
    browser --> home["HomePage<br>exercise and lesson tiles"]
    win --> nav["WorkspaceNavigation"]
    nav --> view["ExercisePage<br>one exercise"]
    nav --> lesson["LessonsPage"]
    nav --> stats["StatsPage"]
    nav --> dbpage["DatabasePage"]
    win --> prefs["SettingsSession"]
    prefs --> appset["AppSettingsDialog"]
    view --> staff["StaffWidget / StaffInput"]
    view --> kb["KeyboardWidget"]
    view --> panel["settings panel<br>(slides in from the right)"]
```

`MainWindow` assembles the toolbar and workspace. `WorkspaceBrowser` owns the catalog, the exercise and lesson lists,
and the page stack. `WorkspaceNavigation` retains an exercise and a lesson while the learner browses tiles or opens
a utility page. `WorkspaceSnapshot` records the return destinations and selections used to rebuild the layout.
`__main__.main()` creates the
`QApplication`, applies the saved theme, opens the database in the user's data folder, asks for a profile name the first time,
and runs the event loop. It makes one [AppSession](alto/application.py) for the learner and, on Linux, the
[MIDI listener](alto/midi.py), and gives it to the window. The session switches profiles, reopens the remembered profile
after a backup is imported, restarts Alto, and owns the Anki Exporter's process, which it closes when the profile or its
history changes and on quit, along with the MIDI connection; the window redraws from its signals.
Settings selects the keyboard and exercise pages consume note events.

### Window commands

The toolbar connects menu actions to window commands when it creates the menu. The toolbar and browser expose navigation requests as signals. Workspace navigation subscribes to those signals when the window creates it. See [TopBar](alto/ui/shell/top_bar.py) and [WorkspaceNavigation](alto/ui/shell/workspace_navigation.py).

| Interaction | Where to follow it |
| --- | --- |
| Open Settings or restore defaults | [SettingsSession](alto/ui/preferences/settings_flow.py) owns the modeless dialog for the window. Restore defaults runs `AppSession.restore_defaults()`, which resets the learner's preferences, the saved settings and every object in `settings.EXERCISE_SETTINGS`, then emits `settings_restored`. The window replaces its workspace when a theme change or reset requires it. |
| Shuffle exercises | [ExerciseShuffle](alto/ui/shell/exercise_shuffle.py) reads the visible exercise rows, checks the learner's schedule, and asks workspace navigation to open the next exercise. |
| Switch profiles | [The profile picker](alto/ui/tools/profile_dialog.py) returns the selection and [AppSession](alto/application.py) switches the learner and remembers it. On its `profile_changed` signal the window closes profile-specific tools and clears the previous learner's activities. |
| Install or remove a plugin | [The plugin workflow](alto/ui/tools/plugin_flow.py) handles the file picker, confirmation, and restart request. |
| Open Anki Exporter | [ExporterSession](alto/ui/tools/anki_exporter.py), held by [AppSession](alto/application.py), opens or raises the exporter and forwards theme changes. The session closes it when the profile or its history changes. |
| Import or export a backup | [The backup workflow](alto/ui/tools/backup_flow.py) confirms the operation and reads or writes the file. |

The menu’s **Check for updates…** runs the [update workflow](alto/ui/tools/update_flow.py).
`alto/updates.py`, which has no Qt, decides what kind of copy is running (installed with the script, a packaged build, or run
from a source folder) from the git address and commit the installer recorded for the package and from `sys.frozen`, and builds
the commands and reads the answers. What the check follows is a setting (`updates/channel`, in Settings → Updates). On the
default **releases** channel the flow asks GitHub's `releases/latest` on a worker thread and compares versions; on **main** it
asks `git ls-remote` for the newest commit. A script install can then run `uv tool install --force git+<url>@<tag>` (or without
the tag, for main) with the output on screen, and restarts through `AppSession.restart()` once OK is pressed.

A packaged copy replaces itself (`alto/selfupdate.py`, no Qt; `alto/ui/tools/package_update.py`, the window). `alto/updates.py` holds what
makes that safe: the public keys, the check of the signature over `SHA256SUMS`, the parsing of the list, and the certifi-based
connection (the bundled Python cannot count on the system's certificate authorities). `selfupdate` works out whether this copy was
installed by `install.sh` or the Windows installer (the only ones it may replace), downloads the signed list, verifies it, then
downloads the one file the list names for this system while hashing it, and unpacks it (Linux). The hand-over starts a program and
returns so that Alto can close: on Windows the installer with fixed arguments, on Linux a short `sh` helper that waits for Alto to end,
runs the new download's `install.sh` and starts Alto again. A copy that cannot do this (an unpacked folder, a build with no key) is
offered the release's download page.

### One question, start to finish

`ExerciseView` is the screen for one exercise. It only ever works with `Exercise` and `Question`:

1. `next_question()` asks `Learner.pick()` for a question and draws it: a staff, a keyboard or only text, and the answer
   buttons the `Question` asks for.
2. An answer goes to `submit()`, which marks it with `Question.check()`, flashes the button, and calls `_record()`.
3. `_record()` times the answer from the question appearing (or the previous attempt) and passes it to `Learner.record()`. Only
   the first attempt counts toward the score and streak.
4. A right answer plays a sound (unless the sound is off, or the exercise has none) and the next question follows. A wrong one
   lets you try again.

The settings panel for the exercise is built by `settings_panel_for(exercise)`. Its `changed` signal is connected to
`next_question`, so an edit applies immediately. The built-in exercises' panels are in `practice/settings/`, one module per
family, and `settings_panel.py` picks the panel and adds the rows every exercise shares. Plugin exercises' panels are in
`pack_settings_panel.py`. All are built from `settings_menu.py`, which has the rows, pages and checklists, and the base classes
that handle moving between pages and saving.

### Drawing

Everything is drawn with `QPainter`, not made from images, so it scales and follows the theme.

- **`staff.py` and `staff_input.py`** draw the staff, clefs, key signatures and notes, and the clickable staff for placing
  a note. **`keyboard.py`** draws a piano to real proportions, and a miniature of all 88 keys for choosing a range.
- **`engraving.py`** loads the SMuFL music fonts in `alto/assets/fonts/` (Bravura, Leland and others) and reads their
  metrics, so noteheads, stems and clefs are engraved the way each font intends. **`notation.py`** is the choice of font and the
  baritone clef style. **`keyboard_styles.py`** is the keyboard's look, with a builder for custom colors.
- **`pictures.py`** holds the small illustrations in the settings panes: clefs, note values, key signatures and ranges.
  **`charts.py`** has the statistics charts, **`icons.py`** the tinted SVG icons, **`style.py`** the application stylesheet
  and **`theme.py`** the light, dark or system color scheme.

`notation.py` and `keyboard_styles.py` must repaint what is on screen when the style changes, but the staff and keyboard
modules import them, not the other way around. So they call hooks that `staff.py` and `keyboard.py` register at import
(`on_redraw`).

### Saved settings

`store.py` is a thin layer over `QSettings` (the organization and application are both "alto"). The window and the panels read
and write through it. The theme, notation font, keyboard style, instrument and the exercise settings are all saved there, not
in the database. Changing the theme calls `MainWindow.rebuild()`, which replaces the widgets inside the same window and restores the workspace snapshot.

## Where things are stored

| What | Where |
|---|---|
| Profiles, answers, per-question history | `alto.db` in the user's data folder, from `QStandardPaths` (`AppDataLocation`) |
| Theme, notation font, keyboard style, instrument, exercise settings, sidebar width and state | `QSettings("alto", "alto")` |
| Fonts, instrument recordings, icons | `alto/assets/`, shipped with the package |

Both stores go into a backup (Export backup… and Import backup… in the menu): one `.altobackup` zip holding the database, the
preferences and a checksummed manifest, written by `alto/learning/backup.py`. Importing replaces everything, so a clean install
comes up exactly as the backup was made.

## Packaging (`packaging/`, `scripts/build-linux.sh`)

A packaged copy is Alto frozen with PyInstaller: `packaging/launcher.py` runs `alto.__main__.main`, and `packaging/alto.spec` adds the
package's data files (`alto/assets`) and metadata (so `importlib.metadata`, and with it `alto --version`, a backup's version and the
update check, work). The same spec is used for Linux and Windows. `scripts/build-linux.sh` builds the Linux download and
`packaging/linux/install.sh` is the script inside it; `scripts/build-windows.ps1` builds the Windows installer from
`packaging/windows/alto.iss`. `.github/workflows/build-packages.yml` builds and tests both, and `release.yml` publishes them when a
version is tagged, signing `SHA256SUMS` with `scripts/sign_release.py`. A frozen copy is told apart at run time by `sys.frozen`
(`alto.updates.is_frozen`), which is why `AppSession.restart()` starts it with no arguments and why it updates itself differently from a
script install.

## Tests

`pytest` runs the tests in `tests/` and the `>>>` examples in every docstring in `alto/`, so the examples cannot go out of date.
The root `conftest.py` gives each doctest a `QApplication` as `app` and points the settings and data folders at a throwaway
directory. `tests/conftest.py` does the same for the tests, closes every window and database a test leaves open, and turns sound
off. Widget tests use Qt's offscreen platform, so no display is needed. `tests/test_docstrings.py` checks that every module,
class and function has a complete NumPy-style docstring.

The lint and type checks (Ruff, Pyright) and the pre-commit and pre-push hooks are described in
[docs/development.md](docs/development.md).
