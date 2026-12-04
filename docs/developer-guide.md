---
title: Quickstart
nav_order: 9.5
nav_group: Developer Guide
children: developer-guide
permalink: /developer-guide/
---
## Development environment

Follow [Development environment]({{ '/developer-guide/environment-setup/' | relative_url }}) to set up your checkout with uv, install the developer tools, and run a first test.

## Application launch

For a code walkthrough, start with [Application launch]({{ '/developer-guide/application-launch/' | relative_url }}). It follows `alto/__main__.py` from the terminal command to the open window. [Main window]({{ '/developer-guide/main-window/' | relative_url }}) continues with how the window is built and rebuilt, and the first click on an exercise tile.

Run `python -m alto` from the repository with the project environment active. The installed `alto` command and the packaged desktop launcher also call `main()` in `alto/__main__.py`.

On a normal launch, `main()` creates the Qt `QApplication`, applies the saved theme, and opens Alto’s SQLite database. The next window depends on the profiles in that database. Select a numbered region in any screenshot, or use the links beneath it, to open the API reference for the class that owns or draws that component.

### First launch

An empty database opens the welcome dialog. **Create profile** passes the name to `Database.add_profile()`. A valid name closes the dialog with the new profile selected. Closing this dialog without creating a profile exits Alto before it opens the main window.

:::{seealso}
- [Database API]({{ '/api/alto.learning.database/class-database/' | relative_url }})
:::

{% include component-shot.html screen="profile-create" width=380 height=200 alt="Welcome to Alto with a name field and a Create profile button." %}

### Returning profiles

`automatic_startup_profile()` first looks for the last-used profile. If it finds one, Alto opens it directly. If there is no remembered match, Alto uses the only profile in the database or, when there are several, opens the chooser shown below. Both the welcome screen and the chooser come from `ProfileDialog`.

:::{seealso}
- [ProfileDialog component guide]({{ '/developer-guide/ui-components/profile-dialog/' | relative_url }})
- [Profile selection code]({{ '/api/alto.application/function-automatic_startup_profile/' | relative_url }})
:::

{% include component-shot.html screen="profile-picker" width=380 height=380 alt="The profile chooser lists Ada and Sam and offers a field for a new profile." %}

### The main window

Once a profile is selected, `main()` constructs a `Learner` for it, passes the learner to `MainWindow`, calls `window.show()`, and enters Qt’s event loop with `app.exec()`. From here a click on a tile or toolbar button determines what code runs next.

:::{seealso}
- [Learner API]({{ '/api/alto.learning.learner/class-learner/' | relative_url }})
:::

On the first launch, the main window opens to the exercise tiles. The toolbar and search field belong to `MainWindow`. The catalog beneath them is a `HomePage`, which lays out the tiles and emits `exercise_chosen` when a learner picks one. Alto remembers whether the catalog last showed exercises or lessons.

{% include component-shot.html screen="home" width=1100 height=720 alt="Alto’s main window with the navigation toolbar, search field, and exercise tiles." %}

## Exercise view

Follow a note from the staff to the graded answer, then turn on **Octave** to trace how the settings rebuild the question.

:::{seealso}
- [Exercise view walkthrough]({{ '/developer-guide/exercise-view/' | relative_url }})
:::

## Exercises

The [exercise class tree]({{ '/developer-guide/exercises/' | relative_url }}) maps each catalog exercise to its Python class and shows where answer choices, constructed answers, and instrument packs get their behavior.

## Screens reached from the main window

### Exercise workspace

Choosing **Note Identification** calls `WorkspaceNavigation.open_exercise()`. It opens an `ExercisePage` for the exercise and the active learner. The staff is a separate widget. When tracing a misplaced note, start with `StaffWidget`. For a click on an answer button, start with `ExerciseView`.

{% include component-shot.html screen="note-identification" width=1100 height=720 alt="Note Identification with the exercise list on the left and a note on the staff above the letter buttons." %}

### Lesson catalog and reader

The graduation-cap button switches the catalog to lessons. `HomePage` uses a `TileCard` for each lesson and emits the lesson’s key when the learner selects it.

{% include component-shot.html screen="lesson-tiles" width=1100 height=720 alt="The lesson catalog with Pitches and Notes, Clef Basics, Intervals, and other lesson tiles." %}

Opening **Pitches and Notes** puts the lesson outline on the left. On the right, `LessonsPage` supplies **Leave lesson** and **Start over**. Inside it, `LessonView` tracks the current step and `StepView` displays that step’s text, example, and question.

{% include component-shot.html screen="lesson-workspace" width=1100 height=720 alt="The first pitch lesson shows two black keys under a bracket and a C on the white key just to their left." %}

### Glossary

The glossary button opens a searchable term list. Selecting **harmonic minor scale** updates the definition, the example on the staff, and the links to related practice. The example uses the same staff class as Note Identification.

{% include component-shot.html screen="glossary" width=1100 height=720 alt="The harmonic minor scale glossary entry with a term list, a staff example, and related exercise tiles." %}

### Statistics

The chart button opens `StatsPage` for the active learner. Changing the exercise or date filter updates both the totals and the graphs. Each chart paints its own data. For example, the stacked bars group questions by the period selected under **Granularity**, while the line beside them shows daily accuracy.

{% include component-shot.html screen="stats" width=1100 height=720 alt="Statistics with filters, six summary tiles, and charts for question volume, accuracy, and speed." %}

### Database and answer details

The database button opens the history browser. `DatabasePage` handles the table choice and search field. To trace where a displayed cell gets its value, follow `RowsModel`, the model behind the table.

The [Database chapter]({{ '/developer-guide/database/' | relative_url }}) diagrams the relationships between profiles, submitted answers, and question summaries, and documents every stored column.

{% include component-shot.html screen="database" width=1100 height=720 alt="The database browser with Answers selected, a search field, and rows of recorded attempts." %}

Double-clicking an answer opens a separate `QuestionPreview` dialog. It recreates the question from the saved record. This chord example has a `StaffWidget` above the answer and timing details.

{% include component-shot.html screen="question-preview" width=560 height=504 alt="A saved Chord Construction question with its staff, correct answer, and recorded response time." %}

### Application settings

**Menu → Settings** opens `AppSettingsDialog`. Under **Appearance → Notation style**, each font sample is a `StyleCard`. The dialog manages the selection, and each card contains its own staff preview.

{% include component-shot.html screen="settings" width=1000 height=640 alt="Application settings showing the category list and the notation font cards." %}

## UI style guide

Compare the colors of these screens and their controls across releases using the paired light and dark screenshots in the [UI style guide]({{ '/developer-guide/ui-style-guide/' | relative_url }}).

## DevOps

For the workflows that build and publish Alto’s desktop packages, see [DevOps]({{ '/developer-guide/devops/' | relative_url }}).
