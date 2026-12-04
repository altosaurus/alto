---
title: Dropdown fields
parent: ui-components
order: 3
permalink: /developer-guide/ui-components/dropdown-fields/
---
`FieldComboBox` is Alto’s shared dropdown for selecting one item from a list. In **Statistics**, for example, the exercise filter shows the exercise’s display name and stores its Python class name as item data. **All exercises** carries the value `None`. When tracing a filter that shows the right label but returns the wrong records, inspect the selected item’s `currentData()`.

:::{seealso}
- [FieldComboBox API]({{ '/api/alto.ui.widgets.dropdown/class-fieldcombobox/' | relative_url }})
- [StatsPage API]({{ '/api/alto.ui.records.stats_dialog/class-statspage/' | relative_url }})
:::

## Closed field and popup

The constructor sets the `field` property so the application stylesheet can style the closed control. Opening the dropdown calls `showPopup()`, which passes the combo box to `style_combo_popup()`. The list view controls scrolling. Its outer window, available through `view().window()`, receives the rounded mask. If the closed field looks right but the open menu has square corners, inspect that outer window.

:::{seealso}
- [Popup styling]({{ '/api/alto.ui.widgets.dropdown/function-style_combo_popup/' | relative_url }})
:::

## Resize and scroll behavior

Qt can resize a popup after it opens. Alto’s event filter reapplies the mask on show and resize, then schedules another pass after Qt finishes sizing the window. To verify a change, run `tests/test_dropdown.py`. It opens a long list in light and dark palettes, checks the popup corners after resizing, and scrolls to the bottom while checking that the selected value stays the same.
