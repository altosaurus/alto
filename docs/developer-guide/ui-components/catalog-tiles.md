---
title: Catalog tiles
parent: ui-components
order: 2
permalink: /developer-guide/ui-components/catalog-tiles/
---
`TileCard` is the button behind each tile in the exercise and lesson catalogs. Its child labels display the icon, category, title, and description. Those labels let mouse events pass through to the button, so clicking the title activates the same control as clicking the icon. The button’s accessible name combines the title and category.

:::{seealso}
- [TileCard API]({{ '/api/alto.ui.shell.home/class-tilecard/' | relative_url }})
:::

## Activation

To trace a click on **Note Identification**, start in `HomePage.__init__()`. It creates an `ExerciseCard` for each exercise class and connects the card’s `clicked` signal to `exercise_chosen`. The signal carries the exercise class. A lesson tile instead sends the lesson’s key through `lesson_chosen`. Follow the corresponding signal into `WorkspaceNavigation` to see which page opens.

:::{seealso}
- [HomePage API]({{ '/api/alto.ui.shell.home/class-homepage/' | relative_url }})
- [WorkspaceNavigation API]({{ '/api/alto.ui.shell.workspace_navigation/class-workspacenavigation/' | relative_url }})
:::

## Lesson progress

`lesson_card()` reads the saved step and supplies it to `TileCard` along with the total number of steps. For a lesson with eight steps, a saved index of `1` produces a **Step 2/8** label and a progress strip filled to one eighth. The label shows where the learner will resume. The strip shows how far they have already gone. Both sit outside the card’s layout, so resuming a lesson leaves its icon and title in the same positions.

:::{seealso}
- [Lesson card factory]({{ '/api/alto.ui.shell.home/function-lesson_card/' | relative_url }})
:::
