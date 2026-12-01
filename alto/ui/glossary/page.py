"""The glossary page: terms, definitions, examples and activities."""

from collections import Counter
from functools import partial
from itertools import pairwise
from math import ceil

from PySide6.QtCore import QSize, QSizeF, Qt, Signal
from PySide6.QtGui import (
    QHideEvent,
    QIcon,
    QKeySequence,
    QResizeEvent,
    QShortcut,
)
from PySide6.QtWidgets import (
    QBoxLayout,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from alto.audio import sounds
from alto.exercises import REGISTRY
from alto.glossary import TERMS
from alto.lessons import LESSONS
from alto.terms import (
    PLUGIN_TERMS,
    GlossaryTerm,
)
from alto.theory.pitch import Note
from alto.ui.appearance.icons import (
    SEARCH,
    set_svg_icon,
)
from alto.ui.appearance.zoom import px
from alto.ui.diagrams.fingerboard import FingerboardWidget
from alto.ui.diagrams.keyboard import KeyboardWidget
from alto.ui.diagrams.reference import ExplorableCircle
from alto.ui.notation.meter_staff import MeterStaff
from alto.ui.notation.staff import StaffWidget
from alto.ui.notation.staff_playback import StaffPlayback
from alto.ui.shell.home import (
    ExerciseCard,
    lesson_card,
)
from alto.ui.widgets import SegmentedControl

_STEP_LABELS = {1: "H", 2: "W", 3: "3H"}
PLUGIN_ROLE = Qt.ItemDataRole.UserRole  # a plugin entry's lookup key


class _DefinitionArea(QScrollArea):
    """
    Lay out the glossary text and its example in a shared scroll area.
    """

    def __init__(self, *, definition: QTextBrowser, example: QWidget) -> None:
        super().__init__()
        self.definition = definition
        self.example = example
        self.setObjectName("glossaryDefinition")
        self.setWidgetResizable(True)

        definition.setObjectName("glossaryText")
        definition.setFrameShape(QFrame.Shape.NoFrame)
        definition.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
        )
        definition.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
        )
        definition.document().documentLayout().documentSizeChanged.connect(
            self._fit_text,
        )

        content = QWidget()
        self.content_layout = QBoxLayout(
            QBoxLayout.Direction.TopToBottom,
            content,
        )
        self.content_layout.setContentsMargins(8, 0, 8, 12)
        self.content_layout.setSpacing(12)
        self.content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.content_layout.addWidget(definition, 1, Qt.AlignmentFlag.AlignTop)
        self.content_layout.addWidget(
            example,
            alignment=Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
        )
        self.setWidget(content)
        self._fit_text(definition.document().size())

    def _fit_text(self, size: QSizeF) -> None:
        """Give the browser enough height for its wrapped document."""
        self.definition.setFixedHeight(ceil(size.height()))

    def resizeEvent(self, event: QResizeEvent) -> None:
        """
        Place the example alongside the definition when both can fit.
        """
        super().resizeEvent(event)
        available = self.viewport().width() - 16  # content margins
        self.example.setFixedWidth(max(px(280), min(available, px(380))))
        wide = available >= 700
        direction = (
            QBoxLayout.Direction.LeftToRight
            if wide
            else QBoxLayout.Direction.TopToBottom
        )
        self.content_layout.setDirection(direction)


class GlossaryPage(QWidget):
    """Display definitions and links beside a searchable term list."""

    back = Signal()
    lesson_requested = Signal(str)
    exercise_requested = Signal(str)

    def __init__(self) -> None:
        """Build the glossary and select its first term."""
        super().__init__()
        self._example_index = 0
        layout = QHBoxLayout(self)
        sidebar = QWidget()
        sidebar.setMaximumWidth(px(210))
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit()
        self.search.setObjectName("glossarySearch")
        self.search.setProperty("field", True)
        self.search.setPlaceholderText("Search terms…")
        self.search.setAccessibleName("Search glossary terms")
        self.search.setClearButtonEnabled(True)
        search_action = self.search.addAction(
            QIcon(),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        set_svg_icon(search_action, SEARCH)
        self.terms = QListWidget()
        self.terms.setObjectName("categories")
        self.terms.setProperty("glossaryBox", True)
        self.terms.setSpacing(2)
        entries = [(name, name, term) for name, term in TERMS.items()]
        for key, term in PLUGIN_TERMS.items():
            entries.extend(
                (name, key, term) for name in (term.name, *term.aliases)
            )
        names = Counter(name.casefold() for name, _, _ in entries)
        labels = Counter(
            (name.casefold(), term.pack) for name, _, term in entries
        )
        for name, key, term in sorted(
            entries,
            key=lambda item: (item[0].casefold(), item[2].pack, item[1]),
        ):
            pack = term.pack
            source = (
                term.pack_id if labels[name.casefold(), pack] > 1 else pack
            )
            label = (
                f"{name} ({source})"
                if pack and names[name.casefold()] > 1
                else name
            )
            row = QListWidgetItem(label)
            row.setSizeHint(QSize(0, px(40)))
            if pack:
                row.setData(PLUGIN_ROLE, key)
            self.terms.addItem(row)
        sidebar_layout.addWidget(self.search)
        sidebar_layout.addWidget(self.terms)
        layout.addWidget(sidebar)
        self.definition = QTextBrowser()
        self.definition.document().setDocumentMargin(14)
        self.definition.setOpenLinks(False)
        self.definition.setAccessibleName(
            "Term definition and related activities",
        )
        main = QVBoxLayout()
        main.setContentsMargins(0, 0, 0, 0)
        demo = QVBoxLayout()
        self.example_circle = ExplorableCircle()
        self.example_circle.set_interactive(False)
        self.example_circle.setFixedHeight(px(280))
        demo.addWidget(self.example_circle)
        self.example_staff = StaffWidget(
            gap=10,
            side=12,
            note_offset=60,
            margin=5,
            compact=True,
        )
        self.example_keyboard = KeyboardWidget()
        self.example_keyboard.max_key_width = px(26)
        demo.addWidget(self.example_staff)
        demo.addWidget(self.example_keyboard)
        self.meter_staff = MeterStaff()
        demo.addWidget(self.meter_staff, alignment=Qt.AlignmentFlag.AlignLeft)
        self.counts = QCheckBox("Show counts")
        self.counts.toggled.connect(self.meter_staff.set_counts_visible)
        self.counts.setChecked(True)
        demo.addWidget(self.counts)
        self.example_board = (
            FingerboardWidget()
        )  # a plugin's term shows its instrument here instead of notation
        self.example_board.setFixedHeight(px(190))
        self.example_board.hide()
        demo.addWidget(self.example_board)
        self.playback = StaffPlayback(
            self,
            highlight=self.example_staff.highlight_column,
        )
        self.playback.step.connect(self.meter_staff.highlight_column)
        self._preview_played = False
        demo_controls = QVBoxLayout()
        self.example_label = QLabel()
        self.example_label.setTextFormat(Qt.TextFormat.PlainText)
        self.example_label.setWordWrap(True)
        demo_controls.addWidget(self.example_label)
        self.next_example = QPushButton("Next example →")
        self.next_example.clicked.connect(self._next_example)
        demo_controls.addWidget(self.next_example)
        self.hear = QPushButton("▶  Hear note")
        self.hear.clicked.connect(self._hear_example)
        demo_controls.addWidget(self.hear)
        demo.addLayout(demo_controls)
        self.demo = QWidget()
        demo.setContentsMargins(0, 0, 0, 0)
        self.demo.setLayout(demo)
        self.definition_area = _DefinitionArea(
            definition=self.definition,
            example=self.demo,
        )
        main.addWidget(self.definition_area, 3)
        self.activity_switch = SegmentedControl(["Exercises", "Lessons"])
        self.activity_switch.chosen.connect(self._show_activities)
        main.addWidget(
            self.activity_switch,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )
        self.activity_body = QWidget()
        self.activity_tiles = QGridLayout(self.activity_body)
        self.activity_tiles.setContentsMargins(14, 14, 14, 14)
        self.activity_tiles.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
        )
        scroll = QScrollArea()
        scroll.setObjectName("glossaryActivities")
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.activity_body)
        main.addWidget(scroll, 2)
        layout.addLayout(main, 1)
        self.search.textChanged.connect(self._filter)
        self.terms.currentItemChanged.connect(self._show_term)
        self.terms.setCurrentRow(0)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, self.back.emit)

    def _filter(self, text: str) -> None:
        """Prefer an exact term over the first partial match."""
        query = text.casefold().strip()
        first = None
        for row in range(self.terms.count()):
            item = self.terms.item(row)
            name = item.text().casefold()
            item.setHidden(query not in name)
            if not item.isHidden() and (first is None or name == query):
                first = item
        self.terms.setCurrentRow(
            self.terms.row(first) if first is not None else -1,
        )
        if first is None:
            self._stop_preview()
            self.definition.setHtml(
                "<h2>No matching terms</h2><p>Try a different search.</p>",
            )
            self.demo.hide()

    def _show_term(
        self,
        item: QListWidgetItem | None,
        _previous: QListWidgetItem | None = None,
    ) -> None:
        """
        Show a term's definition and related lesson and exercise links.
        """
        if item is None:
            self._show_activities(self.activity_switch.current())
            return
        entry = self._entry(item)
        title = entry.name if item.data(PLUGIN_ROLE) else item.text()
        guide = f"<p>{entry.guide}</p>" if entry.guide else ""
        self.definition.setHtml(
            f"<h2>{title}</h2><p>{entry.definition}</p>{guide}",
        )
        self._example_index = 0
        self._update_example()
        self.definition_area.verticalScrollBar().setValue(0)
        self._show_activities(self.activity_switch.current())

    @property
    def example_index(self) -> int:
        """
        Read which of the selected term's examples is showing.

        Returns
        -------
        int
            Count of steps taken through the examples.

        Examples
        --------
        >>> from alto.ui.glossary import GlossaryPage
        >>> GlossaryPage().example_index
        0
        """
        return self._example_index

    def restore_view(self, *, mode: int, example: int) -> None:
        """
        Return the selected term to an earlier tab and example.

        Parameters
        ----------
        mode : int
            Related activities tab: 0 for exercises, 1 for lessons.
        example : int
            Example position, as read from `example_index`.

        Examples
        --------
        >>> from alto.ui.glossary import GlossaryPage
        >>> page = GlossaryPage()
        >>> page.restore_view(mode=1, example=1)
        >>> page.activity_switch.current(), page.example_index
        (1, 1)
        """
        self.activity_switch.set_current(mode)
        self._show_activities(mode)
        self._example_index = example
        self._update_example()

    def _show_activities(self, mode: int) -> None:
        """
        Display related exercise or lesson tiles for the selected term.
        """
        while self.activity_tiles.count():
            entry = self.activity_tiles.takeAt(0)
            widget = entry.widget() if entry is not None else None
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        if self.terms.currentRow() < 0:
            return
        entry = self._entry(self.terms.currentItem())
        if mode == 0:
            keys = entry.exercises
            cards = [cls for cls in REGISTRY if cls.__name__ in keys]
            for column, exercise in enumerate(cards):
                card = ExerciseCard(exercise)
                card.clicked.connect(
                    partial(self.exercise_requested.emit, exercise.__name__),
                )
                self.activity_tiles.addWidget(card, 0, column)
            if not cards:
                self.activity_tiles.addWidget(
                    QLabel("No exercises go with this term yet."),
                    0,
                    0,
                )
        else:
            keys = entry.lessons
            found = [lesson for lesson in LESSONS if lesson.key in keys]
            for column, lesson in enumerate(found):
                card = lesson_card(lesson)
                card.clicked.connect(
                    partial(self.lesson_requested.emit, lesson.key),
                )
                self.activity_tiles.addWidget(card, 0, column)
            if not found:
                self.activity_tiles.addWidget(
                    QLabel("No lessons go with this term yet."),
                    0,
                    0,
                )

    @staticmethod
    def _entry(item: QListWidgetItem) -> GlossaryTerm:
        """
        Find the entry a row of the list stands for.

        Parameters
        ----------
        item : QListWidgetItem
            A row of the term list.

        Returns
        -------
        GlossaryTerm
            The built-in term, or the plugin's entry.
        """
        name = item.data(PLUGIN_ROLE)
        return PLUGIN_TERMS[name] if name else TERMS[item.text()]

    def _next_example(self) -> None:
        """Cycle through the selected term's notation examples."""
        self._example_index += 1
        self._update_example()

    def _update_example(self) -> None:
        """
        Render the notation or keyboard diagram from the same pitches
        used for playback.
        """
        if self.terms.currentRow() < 0:
            return
        self._stop_preview()
        entry = self._entry(self.terms.currentItem())
        if not entry.examples:
            self._show_picture(entry)
            return
        self.demo.show()
        self.next_example.setVisible(len(entry.examples) > 1)
        self.hear.show()
        self.example_board.hide()
        term = entry
        example = term.examples[self._example_index % len(term.examples)]
        self._example = example
        columns = [
            [Note.parse(name) for name in column.split("+")]
            for column in example.pitches.split()
        ]
        self._example_midis = [
            note.midi for column in columns for note in column
        ]
        self.example_circle.setVisible(term.circle)
        if term.circle:
            self.example_circle.select("outer", place=example.signature)
        self.example_keyboard.setVisible(term.keyboard)
        self.meter_staff.setVisible(bool(example.rhythm))
        self.counts.setVisible(bool(example.rhythm))
        self.example_staff.setVisible(not (term.keyboard or example.rhythm))
        if example.rhythm:
            self.meter_staff.show_score(
                tuple(example.rhythm.split()),
                meter=example.meter or (4, 4),
                counts=example.counts,
                bar_line=example.bar_line,
            )
        elif term.keyboard:
            span = (
                min(60, *self._example_midis),
                max(72, *self._example_midis),
            )
            self.example_keyboard.show_keys(self._example_midis, span=span)
        else:
            self.example_staff.wedges = (
                [
                    _STEP_LABELS[abs(right - left)]
                    for left, right in pairwise(self._example_midis)
                ]
                if term.label_steps
                else []
            )
            self.example_staff.show_notes(
                columns,
                clef=example.clef,
                key=example.signature,
            )
        self.example_label.setText(example.caption)
        self.hear.setText(
            "▶  Hear rhythm"
            if example.rhythm
            else "▶  Hear note"
            if len(self._example_midis) == 1
            else "▶  Hear example",
        )

    def _show_picture(self, entry: GlossaryTerm) -> None:
        """
        Show a plugin term's picture with its caption, or nothing if the
        entry has none.

        Parameters
        ----------
        entry : GlossaryTerm
            The entry being shown.
        """
        for widget in (
            self.example_circle,
            self.example_staff,
            self.example_keyboard,
            self.counts,
            self.meter_staff,
            self.next_example,
            self.hear,
        ):
            widget.hide()
        self.example_label.setText(entry.caption)
        self.example_board.show_position(entry.picture)
        self.example_board.setVisible(entry.picture is not None)
        self.demo.setVisible(entry.picture is not None or bool(entry.caption))

    def _hear_example(self) -> None:
        """Play the displayed rhythm or pitches in reading order."""
        if self._example.rhythm and not self._example.pitches:
            durations = self._example.durations_ms()
            sounds.play_rhythm(
                durations,
                levels=self._example.click_levels or (1.0,) * len(durations),
                force=True,
                on_step=self.playback.step.emit,
            )
        elif self.example_staff.isHidden():
            sounds.preview(
                sounds.instrument,
                midis=self._example_midis,
                step_ms=self._example.durations_ms() or 450,
                beat_ms=self._example.beat_ms,
                on_step=self.playback.step.emit
                if self._example.rhythm
                else None,
            )
            self._preview_played = not self._example.rhythm
        else:
            self.playback.play(
                self.example_staff.columns,
                force=True,
                warmup=True,
            )

    def _stop_preview(self) -> None:
        """
        Silence the previous example when the learner changes the
        display.
        """
        self.playback.stop()
        if self._preview_played:
            sounds.stop_all()
            self._preview_played = False

    def hideEvent(self, event: QHideEvent) -> None:
        """
        End the example when leaving the glossary.

        Parameters
        ----------
        event : QHideEvent
            The notification that the glossary has been hidden.
        """
        self._stop_preview()
        super().hideEvent(event)
