"""
Reusable Qt controls: scroll areas, progress bars, practice counts, the
sidebar toggle, the page stack, the help button and pane, and the
segmented switch (`controls`), and the rounded dropdown field
(`dropdown`).

The controls in `controls` are re-exported here, so
`from alto.ui.widgets import SegmentedControl` keeps working. Import
the dropdown from `alto.ui.widgets.dropdown`.

Examples
--------
>>> from alto.ui.widgets import SegmentedControl
>>> from alto.ui.widgets.controls import SegmentedControl as Defined
>>> SegmentedControl is Defined
True
"""

from alto.ui.widgets.controls import (
    HELP_TAB_SETTING,
    HELP_WIDTH,
    CurrentPageStack,
    HelpButton,
    HelpPanel,
    PracticeCounts,
    SegmentedControl,
    SidebarToggle,
    busy_progress_bar,
    vertical_scroll_area,
)

__all__ = [
    "HELP_TAB_SETTING",
    "HELP_WIDTH",
    "CurrentPageStack",
    "HelpButton",
    "HelpPanel",
    "PracticeCounts",
    "SegmentedControl",
    "SidebarToggle",
    "busy_progress_bar",
    "vertical_scroll_area",
]
