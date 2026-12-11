# Working preferences

- Use American English spelling, grammar, vocabulary, and idioms in code, comments, docstrings, documentation, and user-facing text.
- When sharing a diagram, visualization, image preview, or web artifact, always include a clickable HTTP or HTTPS link
  in the response. Show the full URL as the link text so it can be opened in a browser or copied from a terminal.
  Include the link even when the preview is also embedded in chat. For local previews, start or reuse a local server
  and verify that the URL serves the intended content before sharing it.
- Use branches in the existing Alto repository for new work.
- Leave changes uncommitted until the user explicitly asks to commit the current work. Each request applies only
  to the work it covers.
- Use Conventional Commits for commit messages. Write the subject as `type(scope): description` or
  `type: description` when a scope adds little. For example, `fix(notation): scale accidentals with the staff`.
- “Commit and PR” means review the staged changes, make one commit per logical step, then push the branch and
  open or update the pull request. Split changes within a file when they belong to different steps. Keep an
  implementation and its tests together when they form one step.
- Do not create nested Git repositories or separate worktrees unless the user explicitly requests them.

## Functional programming

- Write musical calculations and answer rules as functions with explicit inputs and return values. Preserve the
  caller’s data when deriving a new selection, layout, or grade. See `alto/theory/beat_placement.py` for an example
  where selection order matters for Undo and score order matters for numbering.
- Read exercise preferences when creating the question and pass the relevant values into generation helpers.
  Use the exercise’s supplied random generator so a seed and the same options can reproduce a question.
- Store reusable lookup results as immutable data. When practice or export needs a mutable question from a cached
  template, give the caller its own copy, including nested note and choice lists.
- Let widgets translate input events and apply results. Keep repaint requests, accessibility updates, signals,
  audio playback, and persistence in the components that own them.
- Test musical rules directly with ordinary Python values. Cover interactions such as click, keyboard, Undo, and
  playback in the existing widget tests when those behaviors change.

## Prose style

- Use references to verify facts and standard musical terminology. Write glossary definitions, lessons, exercise
  prompts, and help text in your own words. Avoid copying passages verbatim or closely paraphrasing a source
  sentence by sentence. Keep established terms such as “time signature” intact.
- Prefer short noun phrases for section headings in documentation, lessons, and in-app help. Name the specific topic
  readers will find in the section. Use parallel phrasing for related headings, such as “Major keys with sharps” and
  “Major keys with flats.”
- Use the body text for directions. Under “Major keys with sharps,” the first instruction might be “Find the last sharp
  in the signature, then go up a half step.” Exercise prompts and button labels can also use direct verbs.

## Developer guide source excerpts

- For excerpts from Alto’s Python source, use the `source-listing.html` include and the
  [ExerciseView walkthrough](docs/developer-guide/exercise-view.md) as the visual standard.
  The shared template supplies the file header, numbered gutter, source links, and syntax highlighting.
  Pass the repository-relative `path` and the inclusive `start` and `end` text anchors, as on the
  [AppSession page](docs/developer-guide/ui-controllers/app-session.md), so the excerpt follows edits to the file.

## Developer guide related links

- Put links to related API pages, guides, source files and workflows in a **See also** callout after the paragraph
  they support, one link per line, instead of trailing them after the prose:

  ```markdown
  :::{seealso}
  - [AppSession API]({{ '/api/alto.application/class-appsession/' | relative_url }})
  - [Application launch]({{ '/developer-guide/application-launch/' | relative_url }})
  :::
  ```

- Inside a list item, indent the callout to the item's text. A link that is part of a sentence stays inline, and so
  does a link in a table cell, where a callout cannot go.

## Developer guide diagrams

- Apply the guide’s diagram styles to proposals and previews from the first draft, including standalone web
  artifacts and diagrams shared in chat. Start from the closest walkthrough in the docs and reuse its markup,
  stylesheet, and controls. For build and packaging diagrams, use the Releases walkthrough’s action and artifact
  nodes, legend, and step captions. Check the actual preview at narrow and wide widths in light and dark themes.
- Use the [ProfileDialog walkthrough](docs/developer-guide/ui-components/profile-dialog.md#profile-switch-walkthrough)
  as the visual reference for component diagrams. Reuse `.component-graph` and its node, edge, and label styles
  in `docs/assets/css/site.css`. Draw class names above a divider and fields or methods below it. Connect arrows
  to box borders. Use the subtle accent fill for the featured class and the stronger accent for an active step.
- When showing workspace component lifetimes, use blue for objects that survive a rebuild and green for objects
  recreated on each rebuild. Include a visible text legend with matching swatches and use each color consistently across views.
- Use the walkthrough’s underlined diagram picker for multiple views. For a stepped sequence, show the numbered
  overview first and place joined Back and Next buttons below the diagram on the left. Reserve room for the captions
  so the text below stays in place. Check readability at narrow and wide widths in both documentation themes.

## UI consistency

- When creating or refactoring a UI component, connect its controls' signals to their slots in the component's
  `__init__()`. Pass in any command handlers it needs. For example, `TopBar` connects the Settings action to
  `window.open_settings`, and the window handles opening the dialog. When components need to notify each other,
  expose a signal on the component so callers can subscribe without reaching into its child widgets.

- Write numeric scale degrees with a circumflex (hat) centered directly above the digit, as in **3̂** and **♭3̂**.
  Put any accidental before the digit. In Qt, use the shared renderer in `alto/ui/notation/degree_text.py` for staff captions,
  labels, and buttons so the hat stays centered across fonts.

- Use `CORRECT_ANSWER_COLOR` from `alto/ui/appearance/colors.py` for correct-answer feedback, including animations on sounding notes.
  Correct-answer animations default to green in every theme. Use another color only when explicitly requested.
- When a correct answer plays notes, use the playback step callback to highlight exactly the pitches sounding at each onset.
  Highlight chord tones together, move the highlight for a melody, and clear it when playback ends or is interrupted.
  Follow the shared **Next Question** setting. **Immediately** plays the answer audio without highlighting the music, **Wait** requires Next,
  and **After Animation** advances after feedback. Use the same animation timing when muted.

- Include **Buttons** with **Limited**, **Button count**, and **All** by default whenever buttons are answer choices.
  Use `ChoiceExercise` for new multiple-choice exercises. Show this option in button-answer modes. Editing controls
  and a standalone **Answer** submission button do not qualify.

- For exercise settings, interpret names such as **Clef** or **Clefs**, **Staff Key**, and **Buttons** using the
  [exercise option vocabulary](docs/development.md#exercise-option-vocabulary). Start with the named exercise or
  the listed template and reuse its controls and behavior. “Propose options” asks for a comparison of applicable
  settings. “Add” or “use” asks for implementation. See [how to request exercise options](docs/development.md#requesting-exercise-options).

- Default new exercise options to a settings row that shows the current selection and opens a titled submenu with Back.
  Use radio buttons for one choice and checkboxes for independent choices. A simple on/off option can use an inline switch.
  Group submenu choices at the top with consistent row spacing. Extra window height belongs below the group.
  Use the shared scroll area for long option lists and check the layout at short and tall window sizes.
  Follow the [exercise option procedure](docs/development.md#adding-an-exercise-option).

- Match dropdowns to Alto's existing controls. Use `FieldComboBox` from `alto/ui/widgets/dropdown.py`; it marks the field for the
  shared theme-aware styles in `alto/ui/appearance/style.py` and rounds the popup's outer window as well as its item view.
- Dropdown popup corners must be visibly rounded. Styling only the closed field or inner list is insufficient: retain
  the shared popup mask and verify the open menu, including after resizing and scrolling.
- Preserve the shared rounded border, padding, chevron, focus highlight, and popup colors. Avoid borderless native controls
  or local style overrides unless the user explicitly requests a different appearance.
- Keep long lists scrollable and verify that the closed control, longest notation, and popup fit their intended pane with
  the application stylesheet applied. Use palette colors so light, dark, and custom themes remain consistent.

- Use a standard `QSpinBox` for editable integer settings. Alto’s application stylesheet supplies the rounded field,
  centered value, and stacked step arrows. Give the field a label and accessible name, and check that its widest
  value and both arrows fit in the settings pane. See the [numeric field guidelines](docs/developer-guide/ui-style-guide.md#numeric-fields).

- Match arrow buttons to Alto's shared button styling in `alto/ui/appearance/style.py`. Reuse `arrow_button()` from `alto/ui/practice/settings/settings_menu.py` in settings panels;
  elsewhere, mark `QToolButton` controls with `setProperty("arrowButton", True)`.
- Preserve the shared rounded border, heavier lower edge, palette colors, and hover, focus, pressed, and disabled states.
  Avoid local styling and hardcoded arrow colors unless the user explicitly requests a different appearance.
- Give arrow buttons descriptive tooltips and accessible names. Preserve auto-repeat for endpoint adjustments and check
  that buttons and adjacent labels fit the actual pane with the application stylesheet applied.

- For exercise button groups described by a label, place the label above the buttons, rather than beside them.
  Keep the label and its buttons visible or hidden together, and apply this consistently to answer and input controls.


## Glossary entries

- Add each built-in term as a JSON file under `alto/assets/glossary/<topic>/`. See the
  [glossary authoring format](docs/plugins/api.md#one-file-per-term) for playable examples, practice links, and plugin contributions.

- Match existing glossary entries with a definition, a short explanation, relevant practice links, and an interactive visual
  example. Use the shared example controls to cycle through examples and play their notes when the concept involves sound.
- Choose an illustration that lets the learner see or hear the defining feature. For an interval, show both endpoints.
  Derive playback and step labels from the displayed pitches. Inspect rendered examples at narrow and wide pane sizes,
  including ledger lines, accidentals, and key signatures where relevant.

## Lessons and exercises

- Keep lesson staves left-aligned. Size each white box to the wider of the music and its caption, with a small margin
  around both. Once the example fits, widening the pane should leave extra space outside the box. In a narrow pane,
  let long captions and phrases wrap. Check both widths against the [lesson engraving guidelines](docs/development.md#engraving-lesson-examples).
- Route musical examples and exercise feedback through `alto.audio.sounds`. Use the shared instrument gain for every
  playback path so the same note on the same instrument plays at the same level throughout Alto.
- For playable staff examples, highlight each written note at its audio onset. Light chord tones together and clear the
  playback highlight when the sample ends or the learner leaves the example.
- Group paired lesson staves side by side with a vertical divider and put playback beneath them on the same white
  notation paper. Extend the paper to the panel border in every theme.
  Align the panel with the top of the text on wide panes and insert it after the opening paragraph on narrow panes.
- Organize lessons around a musical concept. Aim for a first pass of 20 minutes or less, including guided activities.
- Order lesson tiles from beginner to advanced. Start with no assumed knowledge and introduce each prerequisite before
  lessons that use it.
- Define each new musical term in plain language at its first use unless an earlier lesson in the sequence already
  taught it. Check captions, controls, questions, and hints as well as the lesson text.
- When introducing an unfamiliar instrument or staff symbol, consider annotating the first illustration. Place a label
  on the feature or point to it with an arrow or bracket so learners can find it before a question asks them to use it.
- Scope each exercise to a specific technique the learner can practice repeatedly. Map exercises to lessons by the
  skills they reinforce. Several exercises can share a lesson, and an exercise can draw on several lessons.
- When designing or revising either, follow the [lesson and exercise authoring procedure](docs/development.md#designing-lessons-and-exercises).
