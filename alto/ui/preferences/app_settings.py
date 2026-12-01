"""
The application-wide settings dialog.

It holds the color theme, the notation font, the keyboard style, the
transitions, instruments, metronome clicks and what updates follow.

Changes apply as soon as they are made. Each style is a card that
previews it.

Examples
--------
>>> dialog = AppSettingsDialog()
>>> dialog.windowTitle()
'Settings'
>>> dialog.categories.currentRow()
0
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import (
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QHideEvent,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from alto import updates
from alto.audio import (
    DEFAULT_METRONOME_CLICK,
    METRONOME_CLICKS,
    sounds,
)
from alto.learning import Learner
from alto.learning.calendar import CALENDAR_SCHEDULERS, SCHEDULERS
from alto.midi import MidiInput
from alto.theory.pitch import Note
from alto.ui import notation
from alto.ui.appearance import music_size
from alto.ui.appearance.theme import (
    FAMILIES,
    USER_PREFIX,
    apply_theme,
    delete_user_theme,
    families,
    family_of,
    save_theme,
    saved_theme,
    upsert_user_theme,
    user_records,
    variant_key,
)
from alto.ui.appearance.zoom import (
    css,
    px,
)
from alto.ui.diagrams import keyboard_styles
from alto.ui.diagrams.keyboard import KeyboardWidget
from alto.ui.diagrams.pictures import ClefPictures
from alto.ui.lessons.lesson_nav import section_item
from alto.ui.midi_input import MidiSourcePicker
from alto.ui.notation.staff import (
    MAX_STEP,
    StaffWidget,
)
from alto.ui.practice.settings.practice_limits import DailyLimitsEditor
from alto.ui.preferences.instrument_picker import (
    InstrumentPicker,
    sound_picker_layout,
)
from alto.ui.preferences.metronome_spectrum import MetronomeSpectrum
from alto.ui.preferences.response_times import ResponseTimeDialog
from alto.ui.preferences.theme_cards import (
    ThemeCard,
    ThemeThumb,
)
from alto.ui.preferences.theme_editor import ThemeEditor
from alto.ui.preferences.transition_preview import TransitionPreview
from alto.ui.shell.transitions import (
    TRANSITIONS,
    save_transition,
    saved_transition,
    transition_named,
)
from alto.ui.store import (
    store,
    text_value,
)
from alto.ui.tools.update_flow import (
    save_channel,
    saved_channel,
)

# what the row that makes a new theme holds in place of a theme's key
NEW_THEME = "__new__"


def load_metronome_click() -> None:
    """
    Apply the saved click or use High pip as the default.

    Examples
    --------
    >>> load_metronome_click()
    >>> sounds.metronome_click in METRONOME_CLICKS
    True
    """
    key = text_value(
        store(),
        key="audio/metronomeClick",
        default=DEFAULT_METRONOME_CLICK,
    )
    sounds.metronome_click = (
        key if key in METRONOME_CLICKS else DEFAULT_METRONOME_CLICK
    )


class _MetronomePicker(QWidget):
    """
    Browse, preview, and apply Alto's metronome sounds.

    Examples
    --------
    >>> _MetronomePicker().list.count()
    3
    """

    def __init__(self) -> None:
        """
        Show the saved click in the sound list and detail card.

        Examples
        --------
        >>> picker = _MetronomePicker()
        >>> picker.use.isEnabled()
        False
        """
        super().__init__()
        self.list = QListWidget()
        self.list.setAccessibleName("Metronome sounds")
        self.list.setObjectName("categories")
        self.list.setFixedWidth(px(220))
        for key, (label, _) in METRONOME_CLICKS.items():
            item = QListWidgetItem(label, self.list)
            item.setData(Qt.ItemDataRole.UserRole, key)
            item.setSizeHint(QSize(0, px(34)))
            if key == sounds.metronome_click:
                self.list.setCurrentItem(item)

        card = QFrame()
        card.setObjectName("helpCard")
        details = QVBoxLayout(card)
        details.setContentsMargins(18, 16, 18, 14)
        details.setSpacing(10)
        self.title = QLabel()
        font = self.title.font()
        font.setPointSizeF(font.pointSizeF() * 1.5)
        font.setBold(True)
        self.title.setFont(font)
        details.addWidget(self.title)
        self.description = QLabel()
        self.description.setWordWrap(True)
        details.addWidget(self.description)
        details.addStretch(1)
        self.spectrum = MetronomeSpectrum()
        sounds.metronome_preview_playing.connect(self.spectrum.set_playing)
        details.addWidget(self.spectrum)
        self.use = QPushButton()
        self.use.clicked.connect(self._apply)
        self.preview = QPushButton("▶  Preview")
        self.preview.setToolTip("Play four clicks at 120 BPM")
        self.preview.clicked.connect(
            lambda: sounds.preview_metronome(self.key),
        )
        actions = QHBoxLayout()
        actions.addWidget(self.use)
        actions.addWidget(self.preview)
        actions.addStretch(1)
        details.addLayout(actions)
        sound_picker_layout(self, choices=self.list, card=card)
        self.list.currentRowChanged.connect(sounds.stop_metronome_preview)
        self.list.currentRowChanged.connect(self._show_click)
        self.list.itemDoubleClicked.connect(self._apply)
        self._show_click()

    @property
    def key(self) -> str:
        """
        Identify the sound currently displayed in the card.

        Returns
        -------
        str
            The bundled click's key.

        Examples
        --------
        >>> _MetronomePicker().key == sounds.metronome_click
        True
        """
        return self.list.currentItem().data(Qt.ItemDataRole.UserRole)

    def _show_click(self) -> None:
        """
        Show the selected sound and mark the one currently in use.

        Examples
        --------
        >>> picker = _MetronomePicker()
        >>> picker.list.setCurrentRow(2)
        >>> picker.title.text()
        'Pencil click'
        """
        title, description = METRONOME_CLICKS[self.key]
        self.title.setText(title)
        self.description.setText(description)
        self.spectrum.set_sound(self.key)
        for row in range(self.list.count()):
            item = self.list.item(row)
            key = item.data(Qt.ItemDataRole.UserRole)
            label, _ = METRONOME_CLICKS[key]
            active = key == sounds.metronome_click
            item.setText(f"{label}  ✓" if active else label)
            font = item.font()
            font.setBold(active)
            item.setFont(font)
        in_use = self.key == sounds.metronome_click
        self.use.setText("In use" if in_use else "Use this sound")
        self.use.setEnabled(not in_use)

    def _apply(self) -> None:
        """
        Save the sound shown in the card.

        Examples
        --------
        >>> picker = _MetronomePicker()
        >>> picker._apply()
        >>> picker.key == sounds.metronome_click
        True
        """
        sounds.metronome_click = self.key
        store().setValue("audio/metronomeClick", self.key)
        self._show_click()

    def hideEvent(self, event: QHideEvent) -> None:
        """
        End the preview when leaving the pane or closing Settings.

        Parameters
        ----------
        event : QHideEvent
            The widget's hide event.

        Examples
        --------
        >>> picker = _MetronomePicker()
        >>> picker.hide()
        """
        sounds.stop_metronome_preview()
        self.spectrum.animation.stop()
        super().hideEvent(event)


class _LazyPages(QStackedWidget):
    """
    A settings stack that builds each page once, when it is first
    selected.

    Examples
    --------
    >>> pages = _LazyPages()
    >>> pages.add_page(lambda: QLabel("First"))
    0
    >>> pages.add_page(lambda: QLabel("Second"))
    1
    >>> pages.setCurrentIndex(1)
    >>> isinstance(pages.currentWidget(), QLabel)
    True
    """

    def __init__(self) -> None:
        """
        Create an empty stack.

        Examples
        --------
        >>> _LazyPages().count()
        0
        """
        super().__init__()
        self._factories: dict[int, Callable[[], QWidget]] = {}
        self.currentChanged.connect(self._ensure_page)

    def add_page(self, factory: Callable[[], QWidget]) -> int:
        """
        Reserve a page, building it immediately only if it becomes the
        selected page.

        Parameters
        ----------
        factory : callable
            Builds the page when it is first selected.

        Returns
        -------
        int
            The page's index.

        Examples
        --------
        >>> _LazyPages().add_page(QWidget)
        0
        """
        index = self.count()
        self._factories[index] = factory
        return self.addWidget(QWidget())

    def _ensure_page(self, index: int) -> None:
        """
        Replace a selected placeholder with its page, keeping every page
        index unchanged.

        Parameters
        ----------
        index : int
            The page that was selected.

        Examples
        --------
        >>> pages = _LazyPages()
        >>> pages.add_page(QWidget)
        0
        >>> pages._ensure_page(0)
        >>> pages.count()
        1
        """
        factory = self._factories.pop(index, None)
        if factory is None:
            return
        page = factory()
        placeholder = self.widget(index)
        assert placeholder is not None
        selected = self.currentIndex()
        blocked = self.blockSignals(True)
        try:
            self.removeWidget(placeholder)
            self.insertWidget(index, page)
            self.setCurrentIndex(selected)
        finally:
            self.blockSignals(blocked)
        placeholder.deleteLater()


class PreviewCard(QPushButton):
    """
    A selectable tile that previews a style: a picture drawn in it, with
    its name and a few words about it underneath.

    Attributes
    ----------
    style_key : str
        The key of the style the card stands for.

    Examples
    --------
    >>> card = PreviewCard(
    ...     QLabel("♪"),
    ...     key="demo",
    ...     title="Demo",
    ...     blurb="A short note.",
    ...     height=120,
    ... )
    >>> (
    ...     card.style_key,
    ...     card.isCheckable(),
    ...     card.height(),
    ... )
    ('demo', True, 120)
    """

    def __init__(
        self,
        preview: QWidget,
        *,
        key: str,
        title: str,
        blurb: str,
        height: int,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the card around its preview.

        Parameters
        ----------
        preview : QWidget
            The picture of the style. Clicks pass through it to the
            card.
        key : str
            The key of the style. Keyword-only.
        title : str
            The style's name, shown in bold. Keyword-only.
        blurb : str
            A few words about the style, shown in small gray type.
            Keyword-only.
        height : int
            The card's height before zooming; every card is 232 wide.
            Keyword-only.
        parent : QWidget or None, default None
            The widget that owns the card. Keyword-only.

        Examples
        --------
        >>> label = QLabel("♪")
        >>> card = PreviewCard(
        ...     label,
        ...     key="demo",
        ...     title="Demo",
        ...     blurb="",
        ...     height=120,
        ... )
        >>> label.testAttribute(
        ...     Qt.WidgetAttribute.WA_TransparentForMouseEvents
        ... )
        True
        """
        super().__init__(parent)
        self.style_key = key
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(px(232), px(height))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(
            8,
            8,
            8,
            6,
        )
        lay.setSpacing(4)
        name = QLabel(f"<b>{title}</b>")
        about = QLabel(blurb)
        about.setStyleSheet(css("color: gray; font-size: 9pt;"))
        about.setWordWrap(True)
        for widget in (preview, name, about):
            widget.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            )
            lay.addWidget(widget)


class StyleCard(PreviewCard):
    """
    A selectable tile that previews a notation style: a short phrase on
    a staff, drawn in that style.

    Attributes
    ----------
    style_key : str
        The key of the style the card stands for.
    staff : StaffWidget
        The preview.

    Examples
    --------
    >>> card = StyleCard(notation.BY_KEY["leland"])
    >>> card.style_key, card.isCheckable()
    ('leland', True)
    """

    def __init__(
        self,
        style: notation.NotationStyle,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the card for a notation style.

        Parameters
        ----------
        style : NotationStyle
            The style to preview; its label and a few words about it are
            shown under the staff.
        parent : QWidget or None, default None
            The widget that owns the card. Keyword-only.

        Examples
        --------
        >>> StyleCard(
        ...     notation.BY_KEY["bravura"]
        ... ).width()
        232
        """
        staff = StaffWidget(
            gap=6.5,
            side=8.0,
            note_offset=44.0,
            margin=3.2,
            compact=True,
        )
        staff.notation_style = style
        staff.setFixedWidth(px(214))
        staff.show_notes(
            [
                [Note(5, letter=1)],
                [Note(5, letter=2, accidental=-1)],
                [Note(5, letter=0)],
                [Note(4, letter=6)],
            ],
            clef="treble",
            key=0,
            value="quarter",
        )
        super().__init__(
            staff,
            key=style.key,
            title=style.label,
            blurb=style.note,
            height=150,
            parent=parent,
        )
        self.staff = staff


# the faint outline of the builder's swatches and chips
RIM = "rgba(136, 136, 136, 0.5)"


class KeyboardCard(PreviewCard):
    """
    A selectable tile that previews a keyboard style: a short stretch of
    keys drawn in that style.

    Attributes
    ----------
    style_key : str
        The key of the style the card stands for.
    keys : KeyboardWidget
        The preview.

    Examples
    --------
    >>> card = KeyboardCard(
    ...     keyboard_styles.BY_KEY["modern"]
    ... )
    >>> card.style_key
    'modern'
    """

    def __init__(
        self,
        style: keyboard_styles.KeyboardStyle,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the card for a keyboard style.

        Parameters
        ----------
        style : KeyboardStyle
            The style to preview; its label and a few words about it are
            shown under the keys.
        parent : QWidget or None, default None
            The widget that owns the card. Keyword-only.

        Examples
        --------
        >>> # noinspection PyUnresolvedReferences
        >>> KeyboardCard(
        ...     keyboard_styles.BY_KEY["classic"]
        ... ).keys.style_override.key
        'classic'
        """
        keys = KeyboardWidget()
        keys.style_override = style
        keys.pad = px(6.0)
        keys.max_key_width = px(16.0)
        keys.setFixedWidth(px(2 * 6 + 10 * 16))  # ten white keys, C4 to E5
        keys.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        keys.show_key(None, span=(60, 76))
        holder = QWidget()
        holder.setFixedHeight(
            px(int(2 * 6 + 30 + 16 * 6.2)),
        )  # room for the tallest strip above the keys
        holder_lay = QVBoxLayout(holder)
        holder_lay.setContentsMargins(0, 0, 0, 0)
        holder_lay.addWidget(
            keys,
            0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter,
        )
        super().__init__(
            holder,
            key=style.key,
            title=style.label,
            blurb=style.note,
            height=222,
            parent=parent,
        )
        self.keys = keys
        layout = self.layout()
        if isinstance(layout, QVBoxLayout):
            layout.addStretch(
                1,
            )  # the text sits under the keys, with the room to spare below it

    def show_style(self, style: keyboard_styles.KeyboardStyle) -> None:
        """
        Redraw the preview in a style.

        The custom card follows the colors being edited.

        Parameters
        ----------
        style : KeyboardStyle
            The style to preview.

        Examples
        --------
        >>> card = KeyboardCard(
        ...     keyboard_styles.BY_KEY["classic"]
        ... )
        >>> card.show_style(
        ...     keyboard_styles.BY_KEY["modern"]
        ... )
        >>> # noinspection PyUnresolvedReferences
        >>> card.keys.style_override.key
        'modern'
        """
        self.keys.style_override = style
        self.keys.refit()


class KeyboardBuilder(QFrame):
    """
    Rows for coloring each part of a keyboard.

    Each has a swatch that opens the color picker, and chips for colors
    named after materials. Changing anything selects
    the Custom style.

    Attributes
    ----------
    changed : Signal
        Emitted after a part is recolored.
    swatches : dict of str to QPushButton
        The swatch of each part ("naturals", "sharps", "case", "felt"
        and "caps").

    Examples
    --------
    >>> builder = KeyboardBuilder()
    >>> sorted(builder.swatches)
    ['caps', 'case', 'felt', 'naturals', 'sharps']
    """

    changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        Build the rows and show each part's current color.

        Parameters
        ----------
        parent : QWidget or None, default None
            The widget that owns the builder.

        Examples
        --------
        >>> KeyboardBuilder().swatches[
        ...     "naturals"
        ... ].width()
        46
        """
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(QLabel("<b>Build your own</b>"))
        about = QLabel(
            "Choose a color for each part, from a material or with the "
            "color picker. "
            "Changing any part switches to the Custom style.",
        )
        about.setWordWrap(True)
        about.setStyleSheet("color: gray;")
        lay.addWidget(about)
        self.swatches: dict[str, QPushButton] = {}
        for part, label, optional in keyboard_styles.COMPONENTS:
            row = QHBoxLayout()
            row.setSpacing(4)
            name = QLabel(label)
            name.setFixedWidth(px(84))
            row.addWidget(name)
            swatch = QPushButton()
            swatch.setFixedSize(px(46), px(24))
            swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            swatch.setToolTip(f"Pick a color for the {label.lower()}")
            swatch.clicked.connect(
                lambda _=False, p=part, t=label: self._pick(p, title=t),
            )
            row.addWidget(swatch)
            row.addSpacing(6)
            self.swatches[part] = swatch
            if optional:
                none = self._chip("None", color=None)
                none.setText("✕")
                none.clicked.connect(
                    lambda _=False, p=part: self._set(p, color=None),
                )
                row.addWidget(none)
            else:
                row.addSpacing(
                    24,
                )  # line the chips up with the rows that have a None chip
            for material, color in keyboard_styles.MATERIALS:
                chip = self._chip(f"{material}  {color}", color=color)
                chip.clicked.connect(
                    lambda _=False, p=part, c=color: self._set(p, color=c),
                )
                row.addWidget(chip)
            row.addStretch(1)
            lay.addLayout(row)
        self.refresh()

    @staticmethod
    def _chip(
        tip: str,
        *,
        color: str | None,
    ) -> QToolButton:
        """
        Make a small round color chip.

        Parameters
        ----------
        tip : str
            The tooltip, such as the material's name and color.
        color : str or None
            The chip's color, or None for the "leave this part out"
            chip.

        Returns
        -------
        QToolButton
            The chip.

        Examples
        --------
        >>> chip_ = KeyboardBuilder._chip(
        ...     "Ivory  #f1e5c6", color="#f1e5c6"
        ... )
        >>> chip_.toolTip()
        'Ivory  #f1e5c6'
        """
        chip = QToolButton()
        chip.setFixedSize(px(20), px(20))
        chip.setToolTip(tip)
        chip.setCursor(Qt.CursorShape.PointingHandCursor)
        if color:
            chip.setStyleSheet(
                css(
                    "QToolButton { background: "
                    f"{color}"
                    "; border: 1px solid "
                    f"{RIM}"
                    "; border-radius: 10px; }",
                ),
            )
        else:
            chip.setStyleSheet(
                css(
                    "QToolButton { border: 1px solid "
                    f"{RIM}"
                    "; border-radius: 10px; color: gray; }",
                ),
            )
        return chip

    def refresh(self) -> None:
        """
        Show each part's current color on its swatch.

        Examples
        --------
        >>> builder = KeyboardBuilder()
        >>> builder.refresh()
        >>> builder.swatches[
        ...     "naturals"
        ... # a color is set, so the swatch shows it, not "none"
        ... ].text()
        ''
        """
        for part, color in keyboard_styles.custom_colors().items():
            swatch = self.swatches[part]
            swatch.setText("" if color else "none")
            swatch.setStyleSheet(
                css(
                    "QPushButton { background: "
                    f"{color}"
                    "; border: 1px solid "
                    f"{RIM}"
                    "; border-radius: 6px; }"
                    if color
                    else (
                        "QPushButton { border: 1px dashed "
                        f"{RIM}"
                        "; border-radius: 6px; color: gray; }"
                    ),
                ),
            )

    def _set(
        self,
        part: str,
        *,
        color: str | None,
    ) -> None:
        """
        Recolor a part (or leave it out) and switch to the custom style.

        Parameters
        ----------
        part : str
            "naturals", "sharps", "case", "felt" or "caps".
        color : str or None
            The new color, or None to leave an optional part out.
            Keyword-only.

        Examples
        --------
        >>> builder = KeyboardBuilder()
        >>> changes = []
        >>> _ = builder.changed.connect(
        ...     lambda: changes.append(1)
        ... )
        >>> builder._set("naturals", color="#ffffff")
        >>> (
        ...     keyboard_styles.custom_colors()[
        ...         "naturals"
        ...     ],
        ...     changes,
        ... )
        ('#ffffff', [1])
        >>> builder._set(
        ...     "naturals",
        ...     color=keyboard_styles.DEFAULT_CUSTOM[
        ...         "naturals"
        ...     ],
        ... )
        >>> keyboard_styles.set_style(
        ...     keyboard_styles.DEFAULT
        ... )
        """
        keyboard_styles.set_custom_color(part, color=color)
        self.refresh()
        self.changed.emit()

    def _pick(
        self,
        part: str,
        *,
        title: str,
    ) -> None:
        """
        Open the color picker for a part and apply the color chosen.

        Parameters
        ----------
        part : str
            "naturals", "sharps", "case", "felt" or "caps".
        title : str
            The part's label, used in the picker's title. Keyword-only.

        Examples
        --------
        >>> KeyboardBuilder()._pick(
        ...     "case", title="Case"
        ... )  # doctest: +SKIP
        """
        current = keyboard_styles.custom_colors()[part] or "#ffffff"
        color = QColorDialog.getColor(
            QColor(current),
            self,
            f"Color for the {title.lower()}",
        )
        if color.isValid():
            self._set(part, color=color.name())


class AppSettingsDialog(QDialog):
    """
    Application-wide settings. Changes apply immediately, and the main
    window can be used while the dialog is open.

    Pages are built when first selected, so hidden previews do not slow
    down opening Settings or changing themes.

    Attributes
    ----------
    theme_changed : bool
        True once the theme has been changed, so the window can be
        rebuilt in it.
    range_changed : bool
        True once exercises started or stopped keeping to the
        instrument's range, or the instrument changed while they do, so
        the exercises can be rebuilt within the new limits.
    categories : QListWidget
        The list of pages on the left: Appearance sections, Sound and
        Updates.
    pages : QStackedWidget
        The page for the chosen category.
    instruments : InstrumentPicker
        The chooser, available after the Instruments page is selected.
    theme_list : QListWidget
        The themes, on the Theme section, with the one in use in bold.
    theme_items : dict of str to QListWidgetItem
        The rows of that list, by the key of the theme's family.
    theme_pages : QStackedWidget
        The card of the theme chosen in the list, or the editor.
    theme_editor : ThemeEditor
        The form that makes a theme of the user's own, or changes one.
    new_theme_item : QListWidgetItem
        The row of the list that makes a new theme.
    theme_cards : dict of str to ThemeCard
        The cards built so far, by the key of the theme's family. A card
        is built when its row is first chosen, because every
        widget makes a change of theme slower; use `card` to get one.
    theme_scrolls : dict of str to QScrollArea
        The scroll area each built card is in, which is what the stack
        shows; use `scroll` to get one.
    theme_thumbs : dict of str to ThemeThumb
        The clickable pictures of every built card, by the key of the
        theme each chooses; use `thumb` to get one.
    transition_list : QListWidget
        The choice of transition, available after the Transitions
        section is first selected.
    transition_items : dict of str to QListWidgetItem
        The rows of that list, by the transition's key.
    transition_preview : TransitionPreview
        Plays the transition that is chosen, beside the choices.
    scheduler_list : QListWidget
        The algorithms on the Practice page, with the current profile's
        choice selected.
    scheduler_description : QLabel
        Explanation of the selected algorithm beside the list.
    music_size : QSpinBox
        The size of a question's music, as a percentage, available
        after the Music size section is first selected.
    music_sample : StaffWidget
        A staff drawn at that size, under the field.

    Examples
    --------
    >>> dialog = AppSettingsDialog()
    >>> dialog.theme_changed
    False
    """

    defaults_requested = Signal()
    theme_selected = Signal(str)
    scheduler_changed = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        learner: Learner | None = None,
        midi_input: MidiInput | None = None,
    ) -> None:
        """
        Build the dialog with the Appearance page showing.

        Parameters
        ----------
        parent : QWidget or None, default None
            The widget that owns the dialog.

        learner : Learner or None
            Profile whose practice preferences can be edited.
        midi_input : MidiInput or None
            The shared keyboard connection, when available.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.currentRow()
        0
        """
        super().__init__(parent)
        self.learner = learner
        self.setWindowTitle("Settings")
        self.setModal(
            False,
        )  # the window stays usable while the settings are open
        self.resize(1000, 640)
        self.theme_changed = False
        self.range_changed = False
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        # The categories sit in a list on the left; choosing one shows
        # its settings on the right.
        self.categories = QListWidget()
        self.categories.setObjectName("categories")  # styled in style.py
        self.categories.setFixedWidth(px(170))
        self.pages = _LazyPages()
        self.appearance_toggle = self._add_category_group(
            "Appearance",
            children=(
                "Theme",
                "Notation style",
                "Keyboard style",
                "Transitions",
                "Music size",
            ),
        )
        self.sound_toggle = self._add_category_group(
            "Sound",
            children=("Instruments", "Metronome"),
        )
        self.pages.add_page(self._appearance_page)
        self.pages.add_page(self._sound_page)
        sections = [("Updates", self._updates_page)]
        if learner is not None:
            sections.append(("Practice", self._practice_page))
        if midi_input is not None:
            sections.append(
                ("MIDI input", lambda: self._midi_page(midi_input)),
            )
        for name, factory in sections:
            index = self.pages.add_page(factory)
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, ("page", index))
            item.setSizeHint(QSize(0, px(36)))
            self.categories.addItem(item)
        self.categories.currentRowChanged.connect(self._select_category)
        self.categories.setCurrentRow(0)
        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.categories)
        body.addWidget(self.pages, 1)
        lay.addLayout(body, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        restore = buttons.addButton(
            "Restore defaults…",
            QDialogButtonBox.ButtonRole.ResetRole,
        )
        restore.clicked.connect(self._restore_defaults)
        buttons.rejected.connect(self.accept)
        lay.addWidget(buttons)

    def _add_category_group(
        self,
        name: str,
        *,
        children: tuple[str, ...],
    ) -> QToolButton:
        """
        Add a sidebar heading and its expandable list of pages.

        Parameters
        ----------
        name : str
            Category heading.
        children : tuple of str
            Page names in the order used by the category's stack.

        Returns
        -------
        QToolButton
            The heading's expand and collapse control.

        Examples
        --------
        >>> AppSettingsDialog().sound_toggle.isChecked()
        True
        """
        parent = QListWidgetItem()
        parent.setData(Qt.ItemDataRole.AccessibleTextRole, name)
        parent.setData(Qt.ItemDataRole.UserRole, (name, -1))
        parent.setSizeHint(QSize(0, px(36)))
        self.categories.addItem(parent)
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(10, 0, 8, 0)
        label = QLabel(name)
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(label, 1)
        toggle = QToolButton()
        toggle.setCheckable(True)
        toggle.setStyleSheet(
            "QToolButton { border: none; background: transparent; }",
        )
        layout.addWidget(toggle)
        self.categories.setItemWidget(parent, row)
        items = []
        for index, title in enumerate(children):
            child = QListWidgetItem(f"\u2003{title}")
            child.setData(Qt.ItemDataRole.UserRole, (name, index))
            child.setSizeHint(QSize(0, px(32)))
            self.categories.addItem(child)
            items.append(child)

        def expand(expanded: bool) -> None:
            """
            Show or hide the category's children.

            Parameters
            ----------
            expanded : bool
                Whether the child rows should be visible.

            Examples
            --------
            The user clicks the category chevron.
            """
            if not expanded and self.categories.currentItem() in items:
                self.categories.setCurrentItem(parent)
            for child in items:
                child.setHidden(not expanded)
            toggle.setText("⌄" if expanded else ">")
            action = "Collapse" if expanded else "Expand"
            toggle.setAccessibleName(f"{action} {name}")
            toggle.setToolTip(toggle.accessibleName())

        toggle.toggled.connect(expand)
        toggle.setChecked(True)
        return toggle

    def _restore_defaults(self) -> None:
        """
        Confirm restoring application and exercise preferences, then
        request the reset.

        Examples
        --------
        >>> _restore_defaults()  # doctest: +SKIP
        """
        answer = QMessageBox.question(
            self,
            "Restore defaults",
            "Restore all app and exercise settings to their defaults? "
            "Custom themes and keyboard colors will be removed. "
            "Profiles and practice history will be kept.",
            QMessageBox.StandardButton.RestoreDefaults
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.RestoreDefaults:
            self.theme_changed = False
            self.accept()
            self.defaults_requested.emit()

    @staticmethod
    def _page() -> tuple[QWidget, QVBoxLayout]:
        """
        Make an empty page with a vertical layout.

        Returns
        -------
        tuple of (QWidget, QVBoxLayout)
            The page and its layout.

        Examples
        --------
        >>> page_, layout = AppSettingsDialog._page()
        >>> layout.count()
        0
        """
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(
            4,
            4,
            4,
            4,
        )
        lay.setSpacing(10)
        return page, lay

    @staticmethod
    def _heading(
        lay: QVBoxLayout,
        *,
        title: str,
        about: str,
    ) -> None:
        """
        Add a heading and a line of gray explanation to a layout.

        Parameters
        ----------
        lay : QVBoxLayout
            The layout to add to.
        title : str
            The heading. Keyword-only.
        about : str
            The explanation under it. Keyword-only.

        Examples
        --------
        >>> layout = QVBoxLayout()
        >>> AppSettingsDialog._heading(
        ...     layout,
        ...     title="Instruments",
        ...     about="The sound used for notes.",
        ... )
        >>> layout.count()
        2
        """
        lay.addWidget(QLabel(f"<h3>{title}</h3>"))
        text = QLabel(about)
        text.setStyleSheet("color: gray;")
        text.setWordWrap(True)
        lay.addWidget(text)

    @staticmethod
    def _about(text: str) -> QLabel:
        """
        Make a line of gray explanatory text.

        Parameters
        ----------
        text : str
            What to say.

        Returns
        -------
        QLabel
            The label, which wraps to fit.

        Examples
        --------
        >>> AppSettingsDialog._about(
        ...     "The music font."
        ... ).text()
        'The music font.'
        """
        label = QLabel(text)
        label.setStyleSheet("color: gray;")
        label.setWordWrap(True)
        return label

    @staticmethod
    def _scrolling(page: QWidget) -> QScrollArea:
        """
        Wrap a page so that it scrolls when it is taller than the
        dialog.

        Parameters
        ----------
        page : QWidget
            The page.

        Returns
        -------
        QScrollArea
            A scroll area holding the page, with no horizontal scroll
            bar.

        Examples
        --------
        >>> page_ = QWidget()
        >>> AppSettingsDialog._scrolling(
        ...     page_
        ... ).widget() is page_
        True
        """
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QScrollArea.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
        )
        area.setWidget(page)
        return area

    def _appearance_page(self) -> QWidget:
        """
        Build the Appearance page.

        It has five sections, selected in the left pane: the color
        theme, the notation style, the keyboard style, the transitions
        and the size of a question's music.

        Returns
        -------
        QWidget
            The page.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.appearance_pages.count()
        6
        """
        page, lay = self._page()
        self.appearance_pages = _LazyPages()
        self.appearance_pages.add_page(
            self._theme_tab,
        )  # its cards and its editor scroll by themselves, not the page
        self.appearance_pages.add_page(
            lambda: self._scrolling(self._notation_tab()),
        )
        self.appearance_pages.add_page(
            lambda: self._scrolling(self._keyboard_tab()),
        )
        self.appearance_pages.add_page(
            lambda: self._scrolling(self._transitions_tab()),
        )
        self.appearance_pages.add_page(
            lambda: self._scrolling(self._music_size_tab()),
        )
        self.appearance_pages.add_page(
            lambda: self._scrolling(self._appearance_summary()),
        )
        self.appearance_pages.setCurrentIndex(5)
        lay.addWidget(self.appearance_pages, 1)
        return page

    def _appearance_summary(self) -> QWidget:
        """
        Summarize the Appearance pages and provide links to each child.

        Returns
        -------
        QWidget
            The overview with links to the child pages.

        Examples
        --------
        >>> _appearance_summary()  # doctest: +SKIP
        """
        return self._category_summary(
            "Appearance",
            about="Customize how Alto looks and moves.",
            toggle=self.appearance_toggle,
            sections=(
                (
                    "Colors & symbols",
                    (
                        ("Theme", "Choose the app colors."),
                        ("Notation style", "Choose the music font."),
                    ),
                ),
                (
                    "Instruments & motion",
                    (
                        ("Keyboard style", "Style the piano keys."),
                        ("Transitions", "Set how pages move."),
                        ("Music size", "Size the questions' staves."),
                    ),
                ),
            ),
        )

    def _category_summary(
        self,
        title: str,
        *,
        about: str,
        toggle: QToolButton,
        sections: tuple[tuple[str, tuple[tuple[str, str], ...]], ...],
    ) -> QWidget:
        """
        Build a category overview with links to its child pages.

        Parameters
        ----------
        title : str
            Category name.
        about : str
            Description under the heading.
        toggle : QToolButton
            Control that reveals the child rows in the sidebar.
        sections : tuple
            Page titles and descriptions grouped by optional headings.

        Returns
        -------
        QWidget
            The category overview.

        Examples
        --------
        >>> AppSettingsDialog().appearance_pages.count()
        6
        """
        page, lay = self._page()
        self._heading(lay, title=title, about=about)
        for heading, children in sections:
            if heading:
                section = QLabel(heading.upper())
                section.setStyleSheet(
                    css(
                        "color: palette(placeholder-text); font-size: 9pt; "
                        "padding-top: 14px;",
                    ),
                )
                lay.addWidget(section)
            for title, description in children:
                button = QPushButton()
                button.setAccessibleName(title)
                button.setAccessibleDescription(description)
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setStyleSheet(
                    css(
                        "QPushButton { text-align: left; border: none; "
                        "border-bottom: 1px solid palette(mid); "
                        "border-radius: 0; background: transparent; "
                        "padding: 0; }"
                        "QPushButton:hover { background: palette(midlight); }"
                        "QPushButton:focus { border: 1px solid "
                        "palette(highlight); }",
                    ),
                )
                contents = QHBoxLayout(button)
                contents.setContentsMargins(8, 14, 12, 14)
                text = QWidget()
                labels = QVBoxLayout(text)
                labels.setContentsMargins(0, 0, 0, 0)
                labels.setSpacing(4)
                title_label = QLabel(title)
                title_label.setStyleSheet("font-weight: bold;")
                labels.addWidget(title_label)
                labels.addWidget(self._about(description))
                contents.addWidget(text, 1)
                contents.addWidget(QLabel("›"))
                button.setMinimumHeight(contents.minimumSize().height())
                for widget in button.findChildren(QWidget):
                    widget.setAttribute(
                        Qt.WidgetAttribute.WA_TransparentForMouseEvents,
                    )
                button.clicked.connect(
                    lambda _checked=False, child=title: self._open_child(
                        toggle,
                        title=child,
                    ),
                )
                lay.addWidget(button)
        lay.addStretch()
        return page

    def _open_child(self, toggle: QToolButton, *, title: str) -> None:
        """
        Reveal a child page and select its sidebar row.

        Parameters
        ----------
        toggle : QToolButton
            The parent category's expand control.
        title : str
            The child page title.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog._open_child(dialog.sound_toggle, title="Instruments")
        """
        toggle.setChecked(True)
        (item,) = self.categories.findItems(
            f"\u2003{title}",
            Qt.MatchFlag.MatchExactly,
        )
        self.categories.setCurrentItem(item)

    def _select_category(self, row: int) -> None:
        """
        Show the selected settings page or category overview.

        Parameters
        ----------
        row : int
            The row of the settings navigation list.

        Examples
        --------
        >>> _select_category()  # doctest: +SKIP
        """
        item = self.categories.item(row)
        if item is None:
            return
        kind, index = item.data(Qt.ItemDataRole.UserRole)
        if kind == "Appearance":
            self.pages.setCurrentIndex(0)
            self.appearance_pages.setCurrentIndex(5 if index == -1 else index)
        elif kind == "Sound":
            self.pages.setCurrentIndex(1)
            self.sound_pages.setCurrentIndex(index + 1)
        else:
            self.pages.setCurrentIndex(index)

    def _theme_tab(self) -> QWidget:
        """
        Build the theme section: the themes in a list on the left, and
        the one chosen in the list on the right.

        The right side is the theme's card, with three pictures one
        above another to click: the theme light, dark, and System,
        which is light or dark as the desktop is and is cut through on a
        slant to show it. Choosing a row uses that theme, in
        whichever of light, dark and System was chosen last. The themes
        the user made are at the top of the list, with a row that
        makes a new one; the editor for them is on the right.

        Returns
        -------
        QWidget
            The page.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> (
        ...     len(dialog.theme_items)
        ...     == len(families()),
        ...     len(dialog.theme_cards),
        ... )  # only the card in view is built
        (True, 1)
        """
        page, lay = self._page()
        body = QHBoxLayout()
        body.setSpacing(18)
        self.theme_list = QListWidget()
        self.theme_list.setObjectName(
            "categories",
        )  # styled as the list of settings pages is
        self.theme_list.setFixedWidth(px(220))
        self.theme_list.setAccessibleName("Themes")
        self.theme_pages = QStackedWidget()
        self.theme_editor = ThemeEditor()
        self.theme_editor.saved.connect(self._save_theme)
        self.theme_editor.canceled.connect(self._fill_themes)
        self.theme_editor.deleted.connect(self._delete_theme)
        self.theme_pages.addWidget(self.theme_editor)
        self.theme_cards = {}
        self.theme_thumbs = {}
        self.theme_items = {}
        self.theme_scrolls = {}
        self._version = family_of(saved_theme())[
            1
        ]  # the version last chosen, which stays as the list is moved
        self.theme_list.currentItemChanged.connect(
            lambda now, _before: self._choose_family(now),
        )
        self._fill_themes()
        body.addWidget(self.theme_list)
        side = QVBoxLayout()
        side.addWidget(self.theme_pages)
        side.addStretch(1)
        body.addLayout(side, 1)
        lay.addLayout(body, 1)
        return page

    def _fill_themes(self, select: str | None = None) -> None:
        """
        Fill the list and the cards: the themes the user made and a row
        to make one, then the built-in themes.

        Parameters
        ----------
        select : str or None, default None
            The key of the theme whose row to choose; None for the theme
            in use.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog._fill_themes()
        >>> dialog.theme_list.item(0).text()
        'MY THEMES'
        """
        self.theme_list.blockSignals(True)
        self.theme_list.clear()
        for scroll in self.theme_scrolls.values():
            self.theme_pages.removeWidget(scroll)
            scroll.deleteLater()
        (
            self.theme_cards,
            self.theme_thumbs,
            self.theme_items,
            self.theme_scrolls,
        ) = {}, {}, {}, {}
        own = [
            (key, label)
            for key, label, _note in families()
            if key.startswith(USER_PREFIX)
        ]
        sections = (
            ("My themes", own, True),
            (
                "Themes",
                [(key, label) for key, label, _note in FAMILIES],
                False,
            ),
        )
        for title, rows, mine in sections:
            self.theme_list.addItem(
                section_item(title, palette=self.palette()),
            )
            for family, label in rows:
                row = QListWidgetItem(label)
                row.setData(Qt.ItemDataRole.UserRole, family)
                row.setSizeHint(QSize(0, px(34)))
                self.theme_list.addItem(row)
                self.theme_items[family] = row
            if mine:
                self.new_theme_item = QListWidgetItem("＋  New theme…")
                self.new_theme_item.setData(
                    Qt.ItemDataRole.UserRole,
                    NEW_THEME,
                )
                self.new_theme_item.setSizeHint(QSize(0, px(34)))
                self.theme_list.addItem(self.new_theme_item)
        self.theme_list.blockSignals(False)
        in_use = saved_theme()
        self._show_theme(in_use)
        family = (
            select
            if select is not None and select in self.theme_items
            else family_of(in_use)[0]
        )
        self.theme_list.setCurrentItem(self.theme_items[family])
        self.theme_pages.setCurrentWidget(self.card_page(family))

    def card(self, family: str) -> ThemeCard:
        """
        Give the card of a theme, building it the first time it is asked
        for.

        Every card is a few dozen widgets, and Qt styles every widget
        again when the theme changes, so only the cards that have
        been looked at exist.

        Parameters
        ----------
        family : str
            The key of the theme's family.

        Returns
        -------
        ThemeCard
            Its card.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> "sage" in dialog.theme_cards
        False
        >>> (
        ...     dialog.card("sage")
        ...     is dialog.card("sage"),
        ...     "sage" in dialog.theme_cards,
        ... )
        (True, True)
        """
        card = self.theme_cards.get(family)
        if card is None:
            card = ThemeCard(family, scale=1.45)
            card.chosen.connect(self._pick_theme)
            card.edit_requested.connect(self._edit_theme)
            scroll = self._scrolling(
                card,
                # a card that does not fit the dialog scrolls, and the
                # list
                # does not
            )
            self.theme_pages.addWidget(scroll)
            self.theme_scrolls[family] = scroll
            self.theme_cards[family] = card
            self.theme_thumbs.update(card.thumbs)
            card.show_current(saved_theme())
        return card

    def card_page(self, family: str) -> QScrollArea:
        """
        Give the scroll area that holds a theme's card, which is the
        page the stack shows for it.

        Parameters
        ----------
        family : str
            The key of the theme's family.

        Returns
        -------
        QScrollArea
            The area, with the card built if it was not yet.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.card_page(
        ...     "sage"
        ... ).widget() is dialog.card("sage")
        True
        """
        self.card(family)
        return self.theme_scrolls[family]

    def thumb(self, key: str) -> ThemeThumb:
        """
        Give the clickable picture that chooses a theme, with the card
        it is on built if it was not yet.

        Parameters
        ----------
        key : str
            The key of the theme, such as "light" or "sage_dark".

        Returns
        -------
        ThemeThumb
            Its picture.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.thumb("sage_dark").isChecked()
        False
        """
        return self.card(family_of(key)[0]).thumbs[key]

    def _choose_family(self, row: QListWidgetItem | None) -> None:
        """
        Show the card of the theme whose row was chosen in the list, and
        use the theme, in the version that was last chosen.

        The row that makes a new theme opens the editor instead, and
        uses nothing.

        Parameters
        ----------
        row : QListWidgetItem or None
            The row that is now chosen.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.thumb("dark").click()
        >>> dialog.theme_list.setCurrentItem(
        ...     dialog.theme_items["sage"]
        ... )
        >>> (
        ...     dialog.theme_pages.currentWidget()
        ...     is dialog.card_page("sage"),
        ...     saved_theme(),
        ... )
        (True, 'sage_dark')
        >>> dialog._pick_theme("system")
        """
        if row is None:
            return
        family = str(row.data(Qt.ItemDataRole.UserRole))
        if family == NEW_THEME:
            self.theme_editor.load(None)
            self.theme_pages.setCurrentWidget(self.theme_editor)
            return
        self.theme_pages.setCurrentWidget(self.card_page(family))
        key = variant_key(family, version=self._version)
        if key != saved_theme():
            self.choose_theme(key)
        self._show_theme(key)

    def _edit_theme(self, family: str) -> None:
        """
        Open the editor on a theme the user made.

        Parameters
        ----------
        family : str
            The theme's key.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog._edit_theme(
        ...     "my_nothing"
        ... )  # no such theme: nothing opens
        >>> dialog.theme_pages.currentWidget() is dialog.theme_editor
        False
        """
        record = next(
            (made for made in user_records() if made["id"] == family),
            None,
        )
        if record is not None:
            self.theme_editor.load(record)
            self.theme_pages.setCurrentWidget(self.theme_editor)

    def _save_theme(self, family: str) -> None:
        """
        Save the theme in the editor, and use it, in the version that
        was last chosen.

        Parameters
        ----------
        family : str
            The theme's key.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog._save_theme  # doctest: +SKIP
        """
        upsert_user_theme(self.theme_editor.record())
        key = variant_key(family, version=self._version)
        self.choose_theme(key)
        self._fill_themes(select=family)

    def _delete_theme(self, family: str) -> None:
        """
        Delete a theme the user made, after asking. If it was in use,
        the desktop's own colors are used instead.

        Parameters
        ----------
        family : str
            The theme's key.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog._delete_theme(
        ...     "my_nothing"
        ... )  # no such theme: nothing to ask
        """
        record = next(
            (made for made in user_records() if made["id"] == family),
            None,
        )
        if record is None:
            return
        asked = QMessageBox.question(
            self,
            "Delete theme",
            f"Delete the theme “{record['name']}”? This cannot be undone.",
        )
        if asked != QMessageBox.StandardButton.Yes:
            return
        if (
            family_of(saved_theme())[0] == family
            # in use: the desktop's own colors first, while the theme
            # can
            # still be let go of
        ):
            self._version = "system"
            self.choose_theme("system")
        delete_user_theme(family)
        self._fill_themes()

    def _show_theme(self, key: str) -> None:
        """
        Mark the theme that is in use in the gallery.

        Parameters
        ----------
        key : str
            The key of the theme in use.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> sage = dialog.card("sage")
        >>> dialog._show_theme("sage_auto")
        >>> (
        ...     dialog.thumb("sage_auto").isChecked(),
        ...     dialog.thumb("sage").isChecked(),
        ... )
        (True, False)
        """
        for card in self.theme_cards.values():
            card.show_current(key)
        for family, row in self.theme_items.items():
            font = row.font()
            font.setBold(
                family == family_of(key)[0],
            )  # the row of the theme in use is bold
            row.setFont(font)

    def _pick_theme(self, key: str) -> None:
        """
        Choose the theme whose picture was clicked, and mark it in the
        gallery.

        Parameters
        ----------
        key : str
            The key of the theme.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog._pick_theme("light")
        >>> (
        ...     saved_theme(),
        ...     dialog.thumb("light").isChecked(),
        ... )
        ('light', True)
        >>> dialog._pick_theme("system")
        """
        self._version = family_of(key)[
            1
        ]  # moving to another theme keeps to this version
        if key != saved_theme():
            self.choose_theme(key)
        self._show_theme(key)

    def _notation_tab(self) -> QWidget:
        """
        Build the notation section: a card for each music font, and the
        choice of how the baritone clef is written.

        Returns
        -------
        QWidget
            The page.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(2)
        >>> sorted(dialog.baritone_buttons)
        ['c', 'f']
        """
        page, lay = self._page()
        lay.addWidget(
            self._about(
                "The music font used to draw clefs, notes and accidentals.",
            ),
        )
        grid = QGridLayout()
        grid.setSpacing(10)
        group = QButtonGroup(self)
        group.setExclusive(True)
        for i, st in enumerate(notation.STYLES):
            card = StyleCard(st)
            card.setChecked(st.key == notation.current().key)
            group.addButton(card)
            card.clicked.connect(
                lambda _=False, k=st.key: self._choose_notation(k),
            )
            grid.addWidget(card, i // 3, i % 3)
        grid.setColumnStretch(3, 1)  # keep the cards at the left edge
        lay.addLayout(grid)

        lay.addSpacing(8)
        lay.addWidget(QLabel("<h3>Baritone clef</h3>"))
        lay.addWidget(
            self._about(
                (
                    "The baritone clef can be written two ways. The staff "
                    "and the notes on it are the same."
                ),
            ),
        )
        self.baritone_buttons = {}
        baritone_group = QButtonGroup(self)
        for kind, label in notation.BARITONE_CLEFS.items():
            radio = QRadioButton(label)
            radio.setChecked(kind == notation.baritone_clef())
            baritone_group.addButton(radio)
            radio.clicked.connect(
                lambda _=False, k=kind: notation.set_baritone_clef(k),
            )
            self.baritone_buttons[kind] = radio
            lay.addWidget(radio)
        self._draw_baritone_icons()
        lay.addStretch(1)
        return page

    def _transitions_tab(self) -> QWidget:
        """
        Build the transitions section: the choices in a list on the
        left, and a preview of the one chosen on the right.

        The transitions are how the home page changes between the
        exercises and the lessons. The preview plays the one chosen
        once, and a Replay button plays it again.

        Returns
        -------
        QWidget
            The page.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(4)
        >>> dialog.transition_list.count() == len(
        ...     TRANSITIONS
        ... )
        True
        >>> (
        ...     dialog.transition_preview.transition.key
        ...     == saved_transition()
        ... )
        True
        """
        page, lay = self._page()
        lay.addWidget(
            self._about(
                (
                    "How the cards change when you switch between the "
                    "exercises and the lessons on the home page."
                ),
            ),
        )
        body = QHBoxLayout()
        body.setSpacing(18)
        self.transition_preview = TransitionPreview()
        name = QLabel()
        name.setStyleSheet(css("font-weight: bold; font-size: 12pt;"))
        about = self._about("")
        self.transition_list = QListWidget()
        self.transition_list.setObjectName(
            "categories",
        )  # styled as the list of settings pages is
        self.transition_list.setFixedWidth(px(220))
        self.transition_list.setAccessibleName("Transitions")
        self.transition_items = {}
        for transition in TRANSITIONS:
            row = QListWidgetItem(transition.label)
            row.setData(Qt.ItemDataRole.UserRole, transition.key)
            row.setSizeHint(QSize(0, px(34)))
            self.transition_list.addItem(row)
            self.transition_items[transition.key] = row
        chosen = saved_transition()
        self.transition_list.setCurrentItem(self.transition_items[chosen])

        def choose(picked_row: QListWidgetItem | None) -> None:
            """
            Remember the transition whose row is chosen, play it in the
            preview and say what it does.

            Parameters
            ----------
            picked_row : QListWidgetItem or None
                The row that is now chosen.

            Examples
            --------
            >>> choose  # doctest: +SKIP
            """
            if picked_row is None:
                return
            picked = transition_named(
                str(picked_row.data(Qt.ItemDataRole.UserRole)),
            )
            save_transition(picked.key)
            self.transition_preview.show_transition(picked.key)
            name.setText(picked.label)
            about.setText(picked.about)

        self.transition_list.currentItemChanged.connect(
            lambda now, _previous: choose(now),
        )
        replay = QPushButton("Replay")
        replay.setToolTip("Play the transition again")
        replay.clicked.connect(self.transition_preview.replay)
        right = QVBoxLayout()
        right.addWidget(self.transition_preview, 1)
        row = QHBoxLayout()
        row.addWidget(name, 1)
        row.addWidget(replay)
        right.addLayout(row)
        right.addWidget(about)
        body.addWidget(self.transition_list)
        body.addLayout(right, 1)
        lay.addLayout(body, 1)
        current = transition_named(chosen)
        self.transition_preview.show_transition(current.key)
        name.setText(current.label)
        about.setText(current.about)
        return page

    def _music_size_tab(self) -> QWidget:
        """
        Build the music size section: how large a question's staves are
        drawn, with a sample staff drawn at that size.

        Returns
        -------
        QWidget
            The page.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(5)
        >>> dialog.music_size.text()
        'Automatic'
        >>> dialog.music_size.setValue(150)
        >>> music_size.percent(), dialog.music_sample.music_scale
        (150, 1.5)
        >>> dialog.music_size.setValue(dialog.music_size.minimum())
        >>> music_size.automatic()
        True
        """
        page, lay = self._page()
        lay.addWidget(
            self._about(
                (
                    "How large the staff, clefs, notes and signs of a "
                    "question are drawn. Automatic draws them as large as "
                    "fits the window, so the answer buttons stay in view. "
                    "It applies on top of the zoom (Ctrl and Plus or "
                    "Minus), which sizes everything in Alto."
                ),
            ),
        )
        lay.addSpacing(8)
        label = QLabel("Music size")
        lay.addWidget(label)
        self.music_size = QSpinBox()
        # one step below the smallest size stands for Automatic
        automatic = music_size.MINIMUM - music_size.STEP
        self.music_size.setRange(
            automatic,
            music_size.MAXIMUM,
        )
        self.music_size.setSpecialValueText("Automatic")
        self.music_size.setSingleStep(music_size.STEP)
        self.music_size.setSuffix("%")
        self.music_size.setValue(
            automatic if music_size.automatic() else music_size.percent(),
        )
        self.music_size.setAccessibleName("Music size")
        self.music_size.setToolTip(
            "Automatic, the default, fits the music to the window",
        )
        label.setBuddy(self.music_size)
        lay.addWidget(self.music_size, alignment=Qt.AlignmentFlag.AlignLeft)
        lay.addSpacing(8)
        self.music_sample = StaffWidget(max_step=MAX_STEP)
        self.music_sample.setAccessibleName("Sample staff")
        self.music_sample.show_notes(
            [
                [Note.parse("C4")],
                [
                    Note.parse("E4"),
                    Note.parse("G4"),
                    Note.parse("B♭4"),
                ],
            ],
            key=-1,
            value="quarter",
        )

        def show(value: int) -> None:
            """
            Save the size and draw the sample staff at it.

            Parameters
            ----------
            value : int
                The percentage.

            Examples
            --------
            The user steps the field up to 120%.
            """
            if value == automatic:
                music_size.set_automatic()
            else:
                music_size.set_percent(value)
            self.music_sample.set_music_scale(music_size.factor())

        show(self.music_size.value())
        self.music_size.valueChanged.connect(show)
        lay.addWidget(self.music_sample, alignment=Qt.AlignmentFlag.AlignLeft)
        lay.addStretch(1)
        return page

    def _choose_notation(self, key: str) -> None:
        """
        Choose a notation font and redraw the baritone pictures in it.

        Parameters
        ----------
        key : str
            A key of `notation.BY_KEY`.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(2)
        >>> dialog._choose_notation("leland")
        >>> notation.current().key
        'leland'
        >>> dialog._choose_notation(notation.DEFAULT)
        """
        notation.set_style(key)
        # the two baritone clefs are pictured in the font just chosen
        self._draw_baritone_icons()

    def _draw_baritone_icons(self) -> None:
        """
        Draw the two ways of writing the baritone clef on their buttons,
        in the notation font in use.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(2)
        >>> dialog._draw_baritone_icons()
        >>> dialog.baritone_buttons["f"].icon().isNull()
        False
        """
        for kind, radio in self.baritone_buttons.items():
            picture = ClefPictures([f"baritone_{kind}"], scale=1.4)
            picture.label_button(radio)

    def _keyboard_tab(self) -> QWidget:
        """
        Build the keyboard section: a card for each style, and the
        builder for your own.

        Returns
        -------
        QWidget
            The page.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(3)
        >>> keyboard_styles.CUSTOM in dialog.keyboard_cards
        True
        """
        page, lay = self._page()
        lay.addWidget(
            self._about(
                (
                    "How the piano keyboard looks: the colors and "
                    "materials of its keys."
                ),
            ),
        )
        grid = QGridLayout()
        grid.setSpacing(10)
        group = QButtonGroup(self)
        group.setExclusive(True)
        self.keyboard_cards = {}
        styles = (*keyboard_styles.STYLES, keyboard_styles.custom_style())
        for i, st in enumerate(styles):
            card = KeyboardCard(st)
            card.setChecked(st.key == keyboard_styles.current().key)
            group.addButton(card)
            card.clicked.connect(
                lambda _=False, k=st.key: keyboard_styles.set_style(k),
            )
            grid.addWidget(card, i // 3, i % 3)
            self.keyboard_cards[st.key] = card
        grid.setColumnStretch(3, 1)  # keep the cards at the left edge
        lay.addLayout(grid)
        self.builder = KeyboardBuilder()
        self.builder.changed.connect(self._custom_edited)
        lay.addWidget(self.builder)
        lay.addStretch(1)
        return page

    def _custom_edited(self) -> None:
        """
        Show the result of recoloring a part on the Custom card and make
        it the chosen one.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(3)
        >>> dialog._custom_edited()
        >>> dialog.keyboard_cards[
        ...     keyboard_styles.CUSTOM
        ... ].isChecked()
        True
        """
        card = self.keyboard_cards[keyboard_styles.CUSTOM]
        card.show_style(keyboard_styles.custom_style())
        card.setChecked(True)

    def _practice_page(self) -> QWidget:
        """
        Build the current profile's question scheduling preference.

        Returns
        -------
        QWidget
            The practice settings page.

        Examples
        --------
        >>> from alto.learning import Database
        >>> db = Database()
        >>> dialog = AppSettingsDialog(
        ...     learner=Learner(
        ...         db, profile=db.add_profile("Ada")
        ...     )
        ... )
        >>> dialog.categories.setCurrentRow(10)
        >>> dialog.scheduler_list.currentItem().text()
        'ASRS'
        """
        page, layout = self._page()
        assert self.learner is not None
        self._heading(
            layout,
            title="Question scheduling",
            about=(
                "Choose how Alto schedules questions for "
                f"{self.learner.profile.name}"
                "."
            ),
        )
        calendar_note = (
            "<p>Exercise tiles show new cards in blue, missed cards "
            "awaiting a correct answer in red, and due reviews in "
            "green. "
            "These daily limits apply to each exercise in both SM-2 and FSRS. "
            "You can change either limit in an exercise’s settings.</p>"
        )
        descriptions = {
            "ASRS": (
                "<h3>Alto Spaced Repetition System (ASRS)</h3>"
                "<p>Practice for as long as you like. Questions you "
                "miss or take longer to answer come up more often. "
                "Questions you answer quickly and correctly appear less"
                " often.</p>"
            ),
            "ARTS": (
                "<h3>Adaptive Response-Time-based Sequencing (ARTS)</h3>"
                "<p>ARTS spaces repetitions by counting the questions "
                "you answer in between. "
                "If you miss a question or take longer to answer it "
                "correctly, it comes back sooner. "
                "A quick, correct answer leaves more room for other "
                "questions.</p>"
            ),
            "SM-2": (
                "<h3>SuperMemo 2 (SM-2)</h3>"
                "<p>Algorithm SM-2, © <a "
                'href="https://www.supermemo.com/">SuperMemo World</a>,'
                " 1991.</p>"
                "<p>Your first answer sets the next review date. During"
                " calibration, a new correct card returns in one day. "
                "After 40 timed answers to an exercise, speed "
                "determines the grade. Speed and button grading use "
                "Anki’s "
                "learning steps instead. Hard repeats the step, Good "
                "advances, and Easy skips to a day-based review.</p>"
                + calendar_note
            ),
            "FSRS": (
                "<h3>Free Spaced Repetition Scheduler (FSRS)</h3>"
                "<p>FSRS uses your review history to estimate how "
                "likely you are to remember each card. "
                "Your first answer updates that estimate. New cards "
                "have short learning steps, and cards you "
                "consistently recall can go longer between reviews.</p>"
                + calendar_note
            ),
        }
        self.scheduler_list = QListWidget()
        self.scheduler_list.setObjectName("categories")
        self.scheduler_list.setAccessibleName("Scheduling algorithms")
        self.scheduler_list.setFixedWidth(px(150))
        for mode in SCHEDULERS:
            item = QListWidgetItem(mode, self.scheduler_list)
            item.setSizeHint(QSize(0, px(34)))

        selected = self.learner.mode
        self.scheduler_list.setCurrentRow(SCHEDULERS.index(selected))
        detail = QFrame()
        detail.setObjectName("detailPane")
        detail_layout = QVBoxLayout(detail)
        detail_layout.setContentsMargins(16, 12, 16, 12)
        self.scheduler_description = QLabel(descriptions[selected])
        self.scheduler_description.setWordWrap(True)
        self.scheduler_description.setOpenExternalLinks(True)
        detail_layout.addWidget(self.scheduler_description)
        self.self_grading = QCheckBox(
            "Grade correct answers with Hard, Good, or Easy",
        )
        self.self_grading.setToolTip(
            (
                "Choose the next interval after a correct answer. A miss "
                "schedules a retry and advances automatically."
            ),
        )
        self.self_grading.setChecked(self.learner.self_grading)
        self.self_grading.setVisible(selected in CALENDAR_SCHEDULERS)
        self.self_grading.toggled.connect(self.learner.set_self_grading)
        self.self_grading.toggled.connect(
            lambda: self.scheduler_changed.emit(),
        )
        detail_layout.addWidget(self.self_grading)
        self.response_times_button = QPushButton("Response-time grading…")
        self.response_times_button.setToolTip(
            "Adjust automatic grades and inspect response times by exercise",
        )
        self.response_times_button.clicked.connect(self._response_times)
        detail_layout.addWidget(self.response_times_button)
        self.daily_limits = DailyLimitsEditor(self.learner)
        self.daily_limits.setVisible(selected in CALENDAR_SCHEDULERS)
        self.daily_limits.changed.connect(self.scheduler_changed)
        detail_layout.addWidget(self.daily_limits)
        detail_layout.addStretch()
        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.scheduler_list)
        body.addWidget(self._scrolling(detail), 1)
        layout.addLayout(body, 1)

        self.scheduler_list.currentTextChanged.connect(
            lambda mode: self.scheduler_description.setText(
                descriptions[mode],
            ),
        )
        self.scheduler_list.currentTextChanged.connect(
            lambda mode: self.daily_limits.setVisible(
                mode in CALENDAR_SCHEDULERS,
            ),
        )
        self.scheduler_list.currentTextChanged.connect(
            lambda mode: self.self_grading.setVisible(
                mode in CALENDAR_SCHEDULERS,
            ),
        )
        self.scheduler_list.currentTextChanged.connect(self.learner.set_mode)
        self.scheduler_list.currentTextChanged.connect(
            lambda: self.scheduler_changed.emit(),
        )
        return page

    def _response_times(self) -> None:
        """
        Open the profile's response-time distribution and grading
        thresholds.

        Examples
        --------
        The exercise picker shows separate samples for staff and
        keyboard note identification.
        """
        assert self.learner is not None
        ResponseTimeDialog(self.learner, parent=self).open()

    def _sound_page(self) -> QWidget:
        """
        Build the Sound category and its two child pages.

        Returns
        -------
        QWidget
            The Sound page stack.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(6)
        >>> dialog.sound_pages.count()
        3
        """
        self.sound_pages = _LazyPages()
        self.sound_pages.add_page(
            lambda: self._category_summary(
                "Sound",
                about="Choose the sounds Alto plays.",
                toggle=self.sound_toggle,
                sections=(
                    (
                        "",
                        (
                            (
                                "Instruments",
                                "Choose the sound for notes.",
                            ),
                            (
                                "Metronome",
                                "Choose and hear the metronome pulse.",
                            ),
                        ),
                    ),
                ),
            ),
        )
        self.sound_pages.add_page(self._instruments_page)
        self.sound_pages.add_page(self._metronome_page)
        return self.sound_pages

    def _metronome_page(self) -> QWidget:
        """
        Build the metronome click chooser.

        Returns
        -------
        QWidget
            The three click choices with the current sound selected.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(8)
        """
        page, lay = self._page()
        self._heading(
            lay,
            title="Metronome",
            about="Select a sound to see its details. "
            "Preview plays four clicks at 120 BPM.",
        )
        lay.addWidget(_MetronomePicker(), 1)
        return page

    def _instruments_page(self) -> QWidget:
        """
        Build the instrument chooser.

        Returns
        -------
        QWidget
            The page.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(7)
        >>> dialog.instruments.list.count() > 0
        True
        """
        page, lay = self._page()
        self._heading(
            lay,
            title="Instruments",
            about="The sound used for notes and for the correct-answer "
            "chime. Choose an instrument to see what it is "
            "made from, and press Hear it to listen.",
        )
        self.instruments = InstrumentPicker()
        self.instruments.range_limit_changed.connect(self._note_range)
        self.instruments.chosen.connect(self._note_range)
        lay.addWidget(self.instruments, 1)
        return page

    def _note_range(self, change: object) -> None:
        """
        Remember that the exercises' limits changed: the limit was
        turned on or off, or another instrument now sounds while it is
        on.

        Parameters
        ----------
        change : object
            The new limit or instrument key; either way the exercises
            need new limits.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> sounds.limit_to_range = True
        >>> dialog._note_range("flute")
        >>> dialog.range_changed
        True
        >>> sounds.limit_to_range = False
        """
        if sounds.limit_to_range or isinstance(change, bool):
            self.range_changed = True

    def _midi_page(self, midi_input: MidiInput) -> QWidget:
        """
        Build the global keyboard input selector.

        Parameters
        ----------
        midi_input : MidiInput
            The application's keyboard connection.

        Returns
        -------
        QWidget
            The MIDI device field and its connection status.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> page = dialog._midi_page(MidiInput(dialog))
        >>> page.findChild(MidiSourcePicker).currentText()
        'Off'
        """
        page, layout = self._page()
        self._heading(
            layout,
            title="MIDI input",
            about=(
                "Choose a keyboard to play answers in Note Identification, "
                "Interval Construction, and Scale Construction."
            ),
        )
        status = QLabel()
        status.setWordWrap(True)
        layout.addWidget(MidiSourcePicker(midi_input, status=status))
        layout.addWidget(status)
        layout.addStretch()
        return page

    def _updates_page(self) -> QWidget:
        """
        Build the Updates page: the version that is running, and whether
        updates follow the main branch.

        Returns
        -------
        QWidget
            The page.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(9)
        >>> dialog.main_channel.isChecked()
        False
        """
        page, lay = self._page()
        self._heading(
            lay,
            title="Updates",
            about=(
                "Choose Tools → Check for updates… to look for a newer "
                "version of Alto."
            ),
        )
        lay.addWidget(QLabel(f"You have Alto {updates.installed_version()}."))
        self.auto_updates = QCheckBox(
            "Automatically check for new releases daily",
        )
        self.auto_updates.setChecked(
            bool(store().value("updates/automatic", True, type=bool)),
        )
        self.auto_updates.toggled.connect(
            lambda on: store().setValue("updates/automatic", on),
        )
        lay.addWidget(self.auto_updates)
        self.main_channel = QCheckBox(
            (
                "Follow the main branch (the latest changes, which may be "
                "unstable)"
            ),
        )
        self.main_channel.setChecked(saved_channel() == updates.MAIN)
        self.main_channel.toggled.connect(self._choose_channel)
        lay.addWidget(self.main_channel)
        lay.addWidget(
            self._about(
                "By default, updates follow releases: a version is "
                "offered once it has been published. With this on, "
                "updates "
                "follow the main branch instead, so you get each change"
                " as soon as it is merged, before it has been released."
                " "
                "This works for a copy installed with the install "
                "script; a packaged copy always follows releases.",
            ),
        )
        lay.addStretch(1)
        return page

    @staticmethod
    def _choose_channel(on: bool) -> None:
        """
        Remember whether updates follow the main branch.

        Parameters
        ----------
        on : bool
            True to follow the main branch, False to follow releases.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.categories.setCurrentRow(9)
        >>> dialog.main_channel.setChecked(True)
        >>> saved_channel()
        'main'
        >>> dialog.main_channel.setChecked(False)
        >>> saved_channel()
        'releases'
        """
        save_channel(updates.MAIN if on else updates.RELEASES)

    def choose_theme(self, key: str) -> None:
        """
        Switch the color theme, remember it, and note that the window
        should be rebuilt in it.

        Parameters
        ----------
        key : str
            "system", "light" or "dark", or the key of a theme with
            colors of its own.

        Examples
        --------
        >>> dialog = AppSettingsDialog()
        >>> dialog.choose_theme("light")
        >>> dialog.theme_changed, saved_theme()
        (True, 'light')
        >>> dialog.choose_theme("system")
        """
        save_theme(key)
        apply_theme(key)
        self.theme_changed = True
        self.theme_selected.emit(key)
