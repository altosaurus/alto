"""
Small widgets shared by several screens: the sidebar toggle, the help
button and pane, and a segmented control.

Examples
--------
>>> SidebarToggle().toolTip()
'Hide exercise list'
"""

from __future__ import annotations

import html
from collections.abc import (
    Callable,
    Sequence,
)

from PySide6.QtCore import (
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from alto.ui.appearance.colors import blend
from alto.ui.appearance.icons import (
    HELP,
    SIDEBAR_CLOSED,
    SIDEBAR_OPEN,
    set_svg_icon,
)
from alto.ui.appearance.zoom import px
from alto.ui.store import store


def vertical_scroll_area(body: QWidget) -> QScrollArea:
    """
    Put a resizable widget in a frameless vertical scroll area.

    Parameters
    ----------
    body : QWidget
        Contents of the viewport.

    Returns
    -------
    QScrollArea
        The scroll area containing the body.

    Examples
    --------
    >>> body = QWidget()
    >>> scroll = vertical_scroll_area(body)
    >>> scroll.widget() is body
    True
    """
    scroll = QScrollArea()
    scroll.setWidget(body)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    return scroll


def busy_progress_bar() -> QProgressBar:
    """
    Create the indeterminate progress indicator used during updates.

    Returns
    -------
    QProgressBar
        A progress bar with no percentage label.

    Examples
    --------
    >>> bar = busy_progress_bar()
    >>> (
    ...     bar.minimum(),
    ...     bar.maximum(),
    ...     bar.isTextVisible(),
    ... )
    (0, 0, False)
    """
    bar = QProgressBar()
    bar.setRange(0, 0)
    bar.setTextVisible(False)
    return bar


class PracticeCounts(QLabel):
    """
    Colored counts for calendar practice on tiles and in the exercise
    screen.

    Examples
    --------
    >>> label = PracticeCounts()
    >>> label.set_counts(
    ...     (2, 3, 1),
    ...     studying=True,
    ...     current="incorrect",
    ... )
    >>> "1 incorrect card" in label.toolTip()
    True
    """

    values: tuple[int, int, int] = (0, 0, 0)

    def set_counts(
        self,
        counts: tuple[int, int, int],
        *,
        studying: bool = False,
        current: str | None = None,
        totals: bool = False,
    ) -> None:
        """
        Show the counts in blue, red, green order and underline the
        active queue.

        Parameters
        ----------
        counts : tuple of int
            Due reviews, new cards, and outstanding incorrect cards.
        studying : bool
            Separate the exercise screen's counts with slashes.
        current : str or None
            The queue of the unanswered card, or None between cards.
        totals : bool
            Label the grid totals and show one queue per line.

        Examples
        --------
        >>> label = PracticeCounts()
        >>> label.set_counts((1, 2, 0))
        >>> label.toolTip().startswith(
        ...     "Blue — 2 new cards available"
        ... )
        True
        """
        self.values = counts
        reviews, new, incorrect = counts
        dark = (
            self.palette().color(QPalette.ColorRole.Button).lightness() < 128
        )
        green, blue, red = (
            ("#82cd93", "#89bbff", "#ff9999")
            if dark
            else ("#226939", "#215fa7", "#aa3030")
        )
        values = (
            (
                "new",
                new,
                blue,
                f"{new} new card{'' if new == 1 else 's'} available",
            ),
            (
                "incorrect",
                incorrect,
                red,
                (
                    f"{incorrect}"
                    " incorrect card"
                    f"{('' if incorrect == 1 else 's')}"
                    " awaiting a correct answer"
                ),
            ),
            (
                "review",
                reviews,
                green,
                f"{reviews} review{'' if reviews == 1 else 's'} due",
            ),
        )
        numbers, descriptions = [], []
        for (key, count, color, description), label in zip(
            values,
            ("New", "Learn", "Due"),
            strict=True,
        ):
            value = f"<u>{count}</u>" if key == current else str(count)
            if totals:
                value = f"{value} {label}"
            numbers.append(f'<b style="color:{color}">{value}</b>')
            descriptions.append(
                description + (" (current card)" if key == current else ""),
            )
        separator = " / " if studying else " &nbsp; "
        self.setText(("<br>" if totals else separator).join(numbers))
        self.setAccessibleName(
            ("Matching exercises, " if totals else "")
            + ", ".join(descriptions),
        )
        if studying:
            self.setToolTip(self.accessibleName())
        else:
            legend = zip(("Blue", "Red", "Green"), descriptions, strict=True)
            self.setToolTip(
                "\n".join(f"{color} — {text}" for color, text in legend),
            )


class SidebarToggle(QToolButton):
    """
    A button that shows or hides the exercise list.

    Connect to `clicked`; the main window decides what to show and calls
    `set_open` to match.

    Examples
    --------
    >>> button = SidebarToggle()
    >>> button.toolTip()
    'Hide exercise list'
    >>> button.set_open(False)
    >>> button.toolTip()
    'Show exercise list'
    """

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        noun: str = "exercise list",
    ) -> None:
        """
        Create the toggle, showing the list as open.

        Parameters
        ----------
        parent : QWidget or None, default None
            The widget that owns the button.
        noun : str, default "exercise list"
            What the list is called in the tooltip: "Hide exercise
            list". Keyword-only.

        Examples
        --------
        >>> SidebarToggle().autoRaise()
        True
        >>> SidebarToggle(noun="lesson list").toolTip()
        'Hide lesson list'
        """
        super().__init__(parent)
        self.noun = noun
        self.setAutoRaise(True)
        self.setIconSize(
            QSize(px(24), px(24)),
        )  # same size as the sound and settings buttons
        self.set_open(True)

    def set_open(self, is_open: bool) -> None:
        """
        Show the icon and tooltip for the list being open or closed.

        Parameters
        ----------
        is_open : bool
            True if the exercise list is showing.

        Examples
        --------
        >>> button = SidebarToggle()
        >>> button.set_open(False)
        >>> button.toolTip()
        'Show exercise list'
        """
        set_svg_icon(self, SIDEBAR_OPEN if is_open else SIDEBAR_CLOSED)
        self.setToolTip(
            f"Hide {self.noun}" if is_open else f"Show {self.noun}",
        )
        self.setAccessibleName(
            f"Hide {self.noun}" if is_open else f"Show {self.noun}",
        )


HELP_WIDTH = 380  # width of the open help pane at 100% zoom
# the name of the help pane's tab chosen last, such as "Controls"
HELP_TAB_SETTING = "ui/helpTab"


class CurrentPageStack(QStackedWidget):
    """
    A stack of pages that takes the size of the page showing, not of
    its largest page.

    A plain `QStackedWidget` is at least as large as every page it
    holds, shown or not. Inside a scroll area, a tall page kept for
    later would then stretch a short one and give it a second
    scrollbar. Here a hidden page's size policy is set to ignored, which
    leaves its layout's minimum out of the stack's, and given back when
    the page shows. A minimum size set on the page itself still counts.

    Examples
    --------
    >>> stack = CurrentPageStack()
    >>> short = QLabel("Short")
    >>> tall = QWidget()  # tall because of what is in it
    >>> inside = QLabel("Tall")
    >>> inside.setMinimumHeight(900)
    >>> QVBoxLayout(tall).addWidget(inside)
    >>> stack.addWidget(short)
    0
    >>> stack.addWidget(tall)
    1
    >>> stack.minimumSizeHint().height() < 900
    True
    >>> stack.setCurrentWidget(tall)
    >>> stack.minimumSizeHint().height() >= 900
    True
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        Build an empty stack.

        Parameters
        ----------
        parent : QWidget or None, default None
            The widget that owns it.

        Examples
        --------
        >>> CurrentPageStack().count()
        0
        """
        super().__init__(parent)
        # each hidden page's own size policy, given back when it shows
        self._policies: dict[QWidget, QSizePolicy] = {}
        self.currentChanged.connect(self._fit_current)
        self.widgetRemoved.connect(self._fit_current)

    def addWidget(self, w: QWidget) -> int:
        """
        Add a page, which counts toward the size only while it shows.

        Parameters
        ----------
        w : QWidget
            The page.

        Returns
        -------
        int
            Its place in the stack.

        Examples
        --------
        >>> stack = CurrentPageStack()
        >>> stack.addWidget(QLabel("First"))
        0
        """
        index = super().addWidget(w)
        self._fit_current()
        return index

    def _fit_current(self) -> None:
        """
        Let only the page showing count toward the stack's size.

        Examples
        --------
        >>> stack = CurrentPageStack()
        >>> first, second = QLabel("1"), QLabel("2")
        >>> _ = stack.addWidget(first), stack.addWidget(second)
        >>> second.sizePolicy().verticalPolicy().name
        'Ignored'
        >>> first.sizePolicy().verticalPolicy().name
        'Preferred'
        """
        current = self.currentWidget()
        pages = [
            page
            for page in (self.widget(i) for i in range(self.count()))
            if page is not None
        ]
        for page in pages:
            if page is current:
                own = self._policies.pop(page, None)
                if own is not None:
                    page.setSizePolicy(own)
            elif page not in self._policies:
                self._policies[page] = page.sizePolicy()
                page.setSizePolicy(
                    QSizePolicy.Policy.Ignored,
                    QSizePolicy.Policy.Ignored,
                )
        for gone in [page for page in self._policies if page not in pages]:
            del self._policies[gone]


class HelpButton(QToolButton):
    """
    A "?" button that opens and closes the help pane beside an exercise.

    Examples
    --------
    >>> button = HelpButton()
    >>> button.toolTip(), button.isCheckable()
    ('How this exercise works', True)
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        Create the button, unchecked.

        Parameters
        ----------
        parent : QWidget or None, default None
            The widget that owns the button.

        Examples
        --------
        >>> HelpButton().isChecked()
        False
        """
        super().__init__(parent)
        self.setAutoRaise(True)
        self.setCheckable(True)
        set_svg_icon(self, HELP)
        self.setIconSize(QSize(px(24), px(24)))
        self.setToolTip("How this exercise works")
        self.setAccessibleName("How this exercise works")


class HelpPanel(QWidget):
    """
    Show an exercise's help in a pane: its name, then the help text and,
    for an exercise that has them, a guide to its controls and one to
    its options, with a switch between them.

    The switch remembers the tab chosen last, by name, for every
    exercise that has it.

    Attributes
    ----------
    text : QLabel
        The help text, as simple HTML.
    switch : SegmentedControl or None
        Switches between **About**, **Controls** and **Options**, or
        None for help with only the text.
    pages : QStackedWidget
        The help text and, after it, the guides, in the switch's order.

    Examples
    --------
    >>> texts = iter(["<b>First</b>", "<b>Second</b>"])
    >>> panel = HelpPanel(lambda: next(texts), title="Demo")
    >>> panel.text.text(), panel.switch is None
    ('<b>First</b>', True)
    >>> panel.refresh()  # the text follows the current settings
    >>> panel.text.text()
    '<b>Second</b>'
    """

    def __init__(
        self,
        text_provider: Callable[[], str],
        *,
        title: str,
        controls: QWidget | None = None,
        options: QWidget | None = None,
    ) -> None:
        """
        Lay out the heading, the switch and the pages.

        Parameters
        ----------
        text_provider : callable
            Called with no arguments for the text, now and on each
            `refresh`, so it can follow the current settings. It
            returns simple HTML. A first line that repeats the title in
            bold is left out, since the heading names the exercise.
        title : str
            The heading, the exercise's name. Keyword-only.
        controls : QWidget or None, default None
            A guide to the exercise's mouse and keyboard controls, shown
            under **Controls**. Keyword-only.
        options : QWidget or None, default None
            A guide to the exercise's settings, shown under
            **Options**. Keyword-only.

        Examples
        --------
        >>> panel = HelpPanel(
        ...     lambda: "<b>Demo</b><br>Press Return.",
        ...     title="Demo",
        ...     controls=QLabel("Keys"),
        ... )
        >>> panel.text.text(), panel.switch is not None
        ('Press Return.', True)
        >>> only_options = HelpPanel(
        ...     lambda: "Help", title="Demo", options=QLabel("Clefs")
        ... )
        >>> assert only_options.switch is not None
        >>> [b.text() for b in only_options.switch.buttons]
        ['About', 'Options']
        """
        super().__init__()
        # called each time, so the text can follow the current settings
        self._text = text_provider
        self._title = title
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setTextFormat(Qt.TextFormat.RichText)
        self.text.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.text.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse,
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(px(8))
        heading = QLabel(f"<h3>{html.escape(title)}</h3>")
        layout.addWidget(heading)
        self.pages = QStackedWidget()
        self.pages.addWidget(vertical_scroll_area(self.text))
        self.switch: SegmentedControl | None = None
        self._tabs = ["About"]
        for name, guide in (("Controls", controls), ("Options", options)):
            if guide is not None:
                self._tabs.append(name)
                self.pages.addWidget(guide)
        if len(self._tabs) > 1:
            switch = SegmentedControl(self._tabs)
            switch.setAccessibleName("Help pages")
            row = QHBoxLayout()
            row.addWidget(switch)
            row.addStretch()
            layout.addLayout(row)
            switch.chosen.connect(self._show_page)
            switch.set_current(self._remembered_tab())
            self.pages.setCurrentIndex(switch.current())
            self.switch = switch
        layout.addWidget(self.pages, 1)
        self.refresh()

    def _remembered_tab(self) -> int:
        """
        Find the tab chosen last among this pane's tabs.

        Returns
        -------
        int
            Its place in the switch, or 0 for **About** when this pane
            does not have it. A number saved by an earlier version, 1,
            meant **Controls**.

        Examples
        --------
        >>> store().setValue(HELP_TAB_SETTING, "Options")
        >>> remembered = HelpPanel(
        ...     lambda: "Help", title="Demo", options=QLabel("Clefs")
        ... )
        >>> remembered.pages.currentIndex()
        1
        >>> store().setValue(HELP_TAB_SETTING, "About")
        """
        chosen = store().value(HELP_TAB_SETTING, "About")
        if chosen in (1, "1"):
            chosen = "Controls"
        if isinstance(chosen, str) and chosen in self._tabs:
            return self._tabs.index(chosen)
        return 0

    def _show_page(self, number: int) -> None:
        """
        Show a page and remember it for the next time help opens.

        Parameters
        ----------
        number : int
            The tab's place in the switch: 0 for **About**.

        Examples
        --------
        >>> panel = HelpPanel(
        ...     lambda: "Help", title="Demo", controls=QLabel("Keys")
        ... )
        >>> panel._show_page(0)
        >>> panel.pages.currentIndex()
        0
        """
        self.pages.setCurrentIndex(number)
        store().setValue(HELP_TAB_SETTING, self._tabs[number])

    def refresh(self) -> None:
        """
        Ask for the help text again and show it.

        Examples
        --------
        >>> panel = HelpPanel(lambda: "Help", title="Demo")
        >>> panel.refresh()
        >>> panel.text.text()
        'Help'
        """
        text = self._text()
        repeated = f"<b>{self._title}</b><br>"
        self.text.setText(text.removeprefix(repeated))


class SegmentedControl(QFrame):
    """
    A pill-shaped row of choices of which exactly one is chosen, like
    the switch between two views.

    Attributes
    ----------
    buttons : list of QPushButton
        One per choice, in order.
    chosen : Signal
        Emitted with the number of the choice when the learner picks
        one.

    Examples
    --------
    >>> control = SegmentedControl(
    ...     ["Exercises", "Lessons"]
    ... )
    >>> control.current()
    0
    >>> control.set_current(1)
    >>> (
    ...     control.current(),
    ...     control.buttons[1].isChecked(),
    ... )
    (1, True)
    """

    chosen = Signal(int)

    def __init__(
        self,
        labels: Sequence[str],
        *,
        icons: Sequence[str] = (),
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the control with the first choice chosen.

        Parameters
        ----------
        labels : sequence of str
            The text of each choice.
        icons : sequence of str, default ()
            The icon of each choice, as the inside of a 24 by 24 SVG;
            fewer than the labels, or none, leaves the rest without.
            Keyword-only.
        parent : QWidget or None, default None
            The widget that owns it. Keyword-only.

        Examples
        --------
        >>> len(
        ...     SegmentedControl(
        ...         ["A", "B", "C"]
        ...     ).buttons
        ... )
        3
        >>> SegmentedControl(
        ...     ["A"], icons=[HELP]
        ... ).buttons[0].icon().isNull()
        False
        """
        super().__init__(parent)
        self.setObjectName("segments")
        row = QHBoxLayout(self)
        row.setContentsMargins(
            3,
            3,
            3,
            3,
        )
        row.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.buttons: list[QPushButton] = []
        self._labels = list(labels)
        for number, label in enumerate(labels):
            button = QPushButton(label)
            button.setToolTip(label)  # still said when the text is hidden
            button.setAccessibleName(label)
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setChecked(number == 0)
            if number < len(icons):
                set_svg_icon(button, icons[number], size=18)
                button.setIconSize(QSize(px(18), px(18)))
            self._group.addButton(button, number)
            button.clicked.connect(
                lambda _=False, n=number: self.chosen.emit(n),
            )
            row.addWidget(button)
            self.buttons.append(button)
        self.restyle()

    def set_compact(self, compact: bool) -> None:
        """
        Show only the icons, or the icons and the text.

        The text is still the tooltip and the name a screen reader says.

        Parameters
        ----------
        compact : bool
            True to hide the text.

        Examples
        --------
        >>> control = SegmentedControl(
        ...     ["Exercises", "Lessons"],
        ...     icons=[HELP, HELP],
        ... )
        >>> control.set_compact(True)
        >>> (
        ...     control.buttons[0].text(),
        ...     control.buttons[0].toolTip(),
        ... )
        ('', 'Exercises')
        >>> control.set_compact(False)
        >>> control.buttons[0].text()
        'Exercises'
        """
        for button, label in zip(self.buttons, self._labels, strict=True):
            button.setText("" if compact else label)

    def current(self) -> int:
        """
        Return the number of the chosen choice.

        Returns
        -------
        int
            The choice, from 0.

        Examples
        --------
        >>> SegmentedControl(["A", "B"]).current()
        0
        """
        return max(self._group.checkedId(), 0)

    def set_current(self, number: int) -> None:
        """
        Choose one, without announcing it.

        Parameters
        ----------
        number : int
            The choice, from 0.

        Examples
        --------
        >>> control = SegmentedControl(["A", "B"])
        >>> control.set_current(1)
        >>> control.current()
        1
        """
        self.buttons[number].setChecked(True)

    def restyle(self) -> None:
        """
        Style the control from the palette now in use: a rounded track
        with the chosen choice raised and tinted.

        A change of theme rebuilds the main window, so the control there
        is drawn afresh in the new colors. One that stays, as in
        the settings, is restyled by calling this.

        Examples
        --------
        >>> "segments" in SegmentedControl(
        ...     ["A", "B"]
        ... ).styleSheet()
        True
        """
        pal = self.palette()
        window, text, base, accent = (
            pal.color(role)
            for role in (
                QPalette.ColorRole.Window,
                QPalette.ColorRole.Text,
                QPalette.ColorRole.Base,
                QPalette.ColorRole.Highlight,
            )
        )
        track = blend(window, b=text, t=0.07)
        sheet = (
            "QFrame#segments { background: "
            f"{track.name()}"
            "; border-radius: 12px; }"
            "QFrame#segments QPushButton { border: 0; border-radius: 9px; "
            "padding: 6px 18px; background: transparent; }"
            "QFrame#segments QPushButton:checked { background: "
            f"{base.name()}"
            "; color: "
            f"{accent.name()}"
            "; "
            f"border: 1px solid {pal.color(QPalette.ColorRole.Mid).name()}; }}"
        )
        self.setStyleSheet(sheet)
