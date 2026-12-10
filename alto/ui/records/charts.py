"""
Small charts drawn with QPainter, in the application's theme colors.

Stacked bars, a line, horizontal bars and a calendar heatmap. Each has a
title, draws a message when there is nothing to
show, and explains the bar or square under the pointer in a tooltip.

Examples
--------
>>> nice_ticks(13)
[0, 5, 10, 15]
>>> chart = StackedBarChart(
...     "Questions answered"
... )
>>> chart.set_data(
...     ["Mon", "Tue"],
...     right=[3, 1],
...     wrong=[1, 0],
... )
>>> chart.right, chart.wrong
([3, 1], [1, 0])
"""

from __future__ import annotations

import math
from collections.abc import (
    Callable,
    Sequence,
)
from datetime import (
    date,
    timedelta,
)
from itertools import pairwise
from statistics import NormalDist

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPalette,
    QPen,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QToolButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from alto.learning.response_times import ResponseTimes
from alto.ui import motion
from alto.ui.appearance import icons
from alto.ui.appearance.colors import (
    CORRECT_ANSWER_COLOR,
    blend,
)
from alto.ui.appearance.zoom import px

GOOD, BAD = (
    QColor(CORRECT_ANSWER_COLOR),
    QColor("#c62828"),
)  # the same greens and reds the exercise feedback uses
# the element under the pointer is drawn this many percent as light (100
# is unchanged)
FOCUS_LIGHTER = 125
DIM_OPACITY = (
    0.45  # the others are drawn this opaque while one is under the pointer
)


def nice_ticks(
    top: float,
    *,
    count: int = 4,
) -> list[float]:
    """
    Return round tick values from 0 up to just above a top value.

    Parameters
    ----------
    top : float
        The largest value to show.
    count : int, default 4
        Roughly how many ticks to aim for. Keyword-only.

    Returns
    -------
    list of float
        Ticks at round steps (1, 2, 2.5, 5 or 10 times a power of ten),
        starting at 0 and reaching at least `top`. Just
        0 and 1 when `top` is not positive.

    Examples
    --------
    >>> nice_ticks(13)
    [0, 5, 10, 15]
    >>> nice_ticks(8)[-1] >= 8
    True
    >>> nice_ticks(0)
    [0.0, 1.0]
    """
    if top <= 0:
        return [0.0, 1.0]
    raw = top / count
    magnitude = 10 ** math.floor(math.log10(raw))
    step = next(
        m * magnitude
        for m in (
            1,
            2,
            2.5,
            5,
            10,
        )
        if m * magnitude >= raw
    )
    n = math.ceil(top / step - 1e-9)
    return [i * step for i in range(n + 1)]


class _Chart(QWidget):
    """
    A titled plot area with a value axis on the left and labels along
    the bottom.

    The base of the other charts: it holds the title and labels, the
    plot area, the colors, and the shared drawing of the
    title, the axes and the hover tooltip.

    Attributes
    ----------
    LEFT, RIGHT, TOP, BOTTOM : int
        The space around the plot area, in pixels.
    title : str
        Drawn at the top left.
    empty : str
        The message drawn instead of the plot when there is nothing to
        show.
    labels : list of str
        The labels along the bottom.
    clicked : Signal
        Emitted with the item that was clicked: a period's index, a
        row's index, or a day. See `_item_at`.
    hovered : object
        The item under the pointer, or None. It is drawn brighter and
        the others fainter.
    selected : object
        The item the page is showing more about, or None. It stays
        emphasized. Set with `set_selected`.

    Examples
    --------
    >>> chart = _Chart(
    ...     "Accuracy", empty="No answers yet."
    ... )
    >>> chart.title, chart.empty
    ('Accuracy', 'No answers yet.')
    """

    LEFT, RIGHT, TOP, BOTTOM = 40, 12, 34, 26

    clicked = Signal(object)

    def __init__(
        self,
        title: str,
        *,
        empty: str = "Nothing to show for this selection.",
        parent: QWidget | None = None,
    ) -> None:
        """
        Create an empty chart.

        Parameters
        ----------
        title : str
            Drawn at the top left.
        empty : str, default "Nothing to show for this selection."
            The message drawn when there is nothing to show.
            Keyword-only.
        parent : QWidget or None, default None
            The widget that owns the chart. Keyword-only.

        Examples
        --------
        >>> _Chart("Speed").minimumWidth()
        260
        """
        super().__init__(parent)
        self.title, self.empty = title, empty
        self.labels: list[str] = []
        self.hovered: object | None = None
        self.selected: object | None = None
        self._pressed: object | None = None
        for name in (
            "LEFT",
            "RIGHT",
            "TOP",
            "BOTTOM",
            "ROW",
        ):  # the margins and rows follow the zoom, as the text does
            if hasattr(type(self), name):
                setattr(self, name, px(getattr(type(self), name)))
        self.setMinimumSize(px(260), px(190))
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.setMouseTracking(True)

    # -- pointing and clicking
    # ------------------------------------------------------------------

    def _item_at(self, pos: QPointF) -> object | None:
        """
        Return the item that can be clicked at a point.

        The base chart has none. Each chart says what its items are: a
        period (by index), a row (by index) or a day.

        Parameters
        ----------
        pos : QPointF
            The position in the widget.

        Returns
        -------
        object or None
            The item, or None if the point is not on one that has
            anything to show.

        Examples
        --------
        >>> _Chart("Speed")._item_at(
        ...     QPointF(10, 10)
        ... ) is None
        True
        """
        return None

    def _set_hovered(self, item: object | None) -> None:
        """
        Highlight an item as the one under the pointer, with a pointing
        hand over it, and repaint if that changed.

        Parameters
        ----------
        item : object or None
            The item, or None when the pointer is on nothing clickable.

        Examples
        --------
        >>> chart = _Chart("Speed")
        >>> chart._set_hovered(2)
        >>> (
        ...     chart.hovered,
        ...     chart.cursor().shape()
        ...     == Qt.CursorShape.PointingHandCursor,
        ... )
        (2, True)
        >>> chart._set_hovered(None)
        >>> (
        ...     chart.hovered,
        ...     chart.cursor().shape()
        ...     == Qt.CursorShape.ArrowCursor,
        ... )
        (None, True)
        """
        if item != self.hovered:
            self.hovered = item
            self.update()
        self.setCursor(
            Qt.CursorShape.ArrowCursor
            if item is None
            else Qt.CursorShape.PointingHandCursor,
        )

    def set_selected(self, item: object | None) -> None:
        """
        Keep an item highlighted, as the one the page is showing more
        about.

        Parameters
        ----------
        item : object or None
            The item, or None to clear the selection.

        Examples
        --------
        >>> chart = _Chart("Speed")
        >>> chart.set_selected(3)
        >>> chart.selected
        3
        """
        if item != self.selected:
            self.selected = item
            self.update()

    def _tone(
        self,
        item: object,
        *,
        color: QColor,
    ) -> QColor:
        """
        Return the color to draw an element in: brighter if it is under
        the pointer or selected, fainter if another is.

        With nothing under the pointer and nothing selected, every
        element is drawn in its own color.

        Parameters
        ----------
        item : object
            The element about to be drawn: a period or row by index, or
            a day.
        color : QColor
            The color it is drawn in when nothing is emphasized.
            Keyword-only.

        Returns
        -------
        QColor
            The color to draw it in. The argument is not changed.

        Examples
        --------
        >>> chart = _Chart("Speed")
        >>> chart._tone(
        ...     0, color=QColor("#2e7d32")
        ... ).name()  # nothing emphasized
        '#2e7d32'
        >>> chart.hovered = 1
        >>> chart._tone(
        ...     1, color=QColor("#2e7d32")
        ... ).lightness() > QColor(
        ...     "#2e7d32"
        ... ).lightness()
        True
        >>> chart._tone(
        ...     0, color=QColor("#2e7d32")
        ... ).alphaF() < 1.0
        True
        """
        if self.hovered is None and self.selected is None:
            return color
        if item in (self.hovered, self.selected):
            return color.lighter(FOCUS_LIGHTER)
        faint = QColor(color)
        faint.setAlphaF(color.alphaF() * DIM_OPACITY)
        return faint

    def _column_at(self, pos: QPointF) -> int | None:
        """
        Return the period whose column of the plot a point is in, for
        the charts that have a column for each label.

        Parameters
        ----------
        pos : QPointF
            The position in the widget.

        Returns
        -------
        int or None
            The index of the label, or None if there are none or the
            point is outside the plot.

        Examples
        --------
        >>> chart = _Chart("Speed")
        >>> chart.resize(400, 300)
        >>> chart.labels = ["a", "b"]
        >>> area = chart._plot()
        >>> (
        ...     chart._column_at(
        ...         QPointF(
        ...             area.left() + 5,
        ...             area.center().y(),
        ...         )
        ...     ),
        ...     chart._column_at(QPointF(5, 5)),
        ... )
        (0, None)
        """
        plot, n = self._plot(), len(self.labels)
        if not n or not plot.contains(pos):
            return None
        return min(int((pos.x() - plot.left()) // (plot.width() / n)), n - 1)

    def _track(self, event: QMouseEvent) -> None:
        """
        Follow the pointer: highlight the item under it.

        Parameters
        ----------
        event : QMouseEvent
            The mouse move.

        Examples
        --------
        >>> from PySide6.QtCore import QEvent
        >>> chart = _Chart("Speed")
        >>> point = QPointF(5, 5)
        >>> chart._track(
        ...     QMouseEvent(
        ...         QEvent.Type.MouseMove,
        ...         point,
        ...         point,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...     )
        ... )
        >>> chart.hovered is None
        True
        """
        self._set_hovered(self._item_at(event.position()))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        Remember which item a left click went down on.

        Parameters
        ----------
        event : QMouseEvent
            The mouse press.

        Examples
        --------
        >>> from PySide6.QtCore import QEvent
        >>> chart = _Chart("Speed")
        >>> point = QPointF(5, 5)
        >>> chart.mousePressEvent(
        ...     QMouseEvent(
        ...         QEvent.Type.MouseButtonPress,
        ...         point,
        ...         point,
        ...         Qt.MouseButton.LeftButton,
        ...         Qt.MouseButton.LeftButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...     )
        ... )
        >>> chart._pressed is None
        True
        """
        self._pressed = (
            self._item_at(event.position())
            if event.button() == Qt.MouseButton.LeftButton
            else None
        )

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """
        Announce the item that was clicked: the one the button went down
        on and came up on.

        Pressing on one item and releasing on another, or off the chart,
        is not a click.

        Parameters
        ----------
        event : QMouseEvent
            The mouse release.

        Examples
        --------
        >>> from PySide6.QtCore import QEvent
        >>> class Everywhere(
        ...     _Chart
        ... ):  # a chart with an item under every point
        ...     def _item_at(self, pos):
        ...         return 4
        >>> chart = Everywhere("Speed")
        >>> got = []
        >>> _ = chart.clicked.connect(got.append)
        >>> point = QPointF(5, 5)
        >>> press = QMouseEvent(
        ...     QEvent.Type.MouseButtonPress,
        ...     point,
        ...     point,
        ...     Qt.MouseButton.LeftButton,
        ...     Qt.MouseButton.LeftButton,
        ...     Qt.KeyboardModifier.NoModifier,
        ... )
        >>> release = QMouseEvent(
        ...     QEvent.Type.MouseButtonRelease,
        ...     point,
        ...     point,
        ...     Qt.MouseButton.LeftButton,
        ...     Qt.MouseButton.NoButton,
        ...     Qt.KeyboardModifier.NoModifier,
        ... )
        >>> chart.mousePressEvent(press)
        >>> chart.mouseReleaseEvent(release)
        >>> got
        [4]
        """
        item, pressed, self._pressed = (
            self._item_at(event.position()),
            self._pressed,
            None,
        )
        if (
            event.button() == Qt.MouseButton.LeftButton
            and item is not None
            and item == pressed
        ):
            self.clicked.emit(item)

    def leaveEvent(self, event: QEvent) -> None:
        """
        Remove the highlight and the tooltip when the pointer leaves the
        chart.

        Parameters
        ----------
        event : QEvent
            The leave event.

        Examples
        --------
        >>> from PySide6.QtCore import QEvent
        >>> chart = _Chart("Speed")
        >>> chart._set_hovered(1)
        >>> chart.leaveEvent(QEvent(QEvent.Type.Leave))
        >>> chart.hovered is None
        True
        """
        self._set_hovered(None)
        QToolTip.hideText()
        super().leaveEvent(event)

    # -- colors
    # ------------------------------------------------------------------

    def _ink(self) -> QColor:
        """
        Return the color of text and lines in the current theme.

        Returns
        -------
        QColor
            The palette's text color.

        Examples
        --------
        >>> _Chart("Speed")._ink().isValid()
        True
        """
        return self.palette().color(QPalette.ColorRole.Text)

    def _soft(self) -> QColor:
        """
        Return a muted color for axis labels, between the background and
        the text color.

        Returns
        -------
        QColor
            The blended color.

        Examples
        --------
        >>> _Chart("Speed")._soft().isValid()
        True
        """
        return blend(
            self.palette().color(QPalette.ColorRole.Base),
            b=self._ink(),
            t=0.55,
        )

    def _grid(self) -> QColor:
        """
        Return a faint color for grid lines, close to the background.

        Returns
        -------
        QColor
            The blended color.

        Examples
        --------
        >>> _Chart("Speed")._grid().isValid()
        True
        """
        return blend(
            self.palette().color(QPalette.ColorRole.Base),
            b=self._ink(),
            t=0.16,
        )

    def _plot(self) -> QRectF:
        """
        Return the area the data is drawn in.

        Returns
        -------
        QRectF
            The widget less the margins for the title, the value axis
            and the labels, and never smaller than 10 by 10.

        Examples
        --------
        >>> chart = _Chart("Speed")
        >>> chart.resize(400, 300)
        >>> area = chart._plot()
        >>> (
        ...     area.x(),
        ...     area.y(),
        ...     area.width(),
        ...     area.height(),
        ... )
        (40.0, 34.0, 348.0, 240.0)
        """
        return QRectF(
            self.LEFT,
            self.TOP,
            max(self.width() - self.LEFT - self.RIGHT, 10),
            max(self.height() - self.TOP - self.BOTTOM, 10),
        )

    # -- shared drawing
    # ------------------------------------------------------------------

    def _add_header(self, control: QWidget) -> QLabel:
        """
        Lay out the title and its control above the plot.

        Parameters
        ----------
        control : QWidget
            Control on the right of the title.

        Returns
        -------
        QLabel
            The title label, which wraps on narrow charts.

        Examples
        --------
        The review calendar shares its header with the month toggle.
        """
        heading = QLabel(self.title)
        heading.setWordWrap(True)
        font = self.font()
        font.setBold(True)
        heading.setFont(font)
        header = QHBoxLayout()
        header.addWidget(heading, 1)
        header.addWidget(
            control,
            0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, self.RIGHT, 0)
        layout.setSpacing(0)
        layout.addLayout(header)
        layout.addStretch()
        return heading

    def _frame(self, p: QPainter) -> None:
        """
        Prepare the painter and draw the title.

        Parameters
        ----------
        p : QPainter
            The painter, which is set to anti-alias and left with the
            normal font.

        Examples
        --------
        >>> from PySide6.QtGui import QImage
        >>> chart = _Chart("Speed")
        >>> chart.resize(400, 300)
        >>> image = QImage(
        ...     400, 300, QImage.Format.Format_ARGB32
        ... )
        >>> image.fill(QColor("white"))
        >>> painter = QPainter(image)
        >>> chart._frame(painter)
        >>> painter.end()
        True
        """
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(self._ink())
        title_font = QFont(self.font())
        title_font.setBold(True)
        p.setFont(title_font)
        p.drawText(
            QRectF(
                0,
                4,
                self.width(),
                22,
            ),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.title,
        )
        p.setFont(self.font())

    def _message(
        self,
        p: QPainter,
        *,
        text: str,
    ) -> None:
        """
        Draw a message in the middle of the plot area.

        Parameters
        ----------
        p : QPainter
            The painter to draw with.
        text : str
            The message, which wraps to fit. Keyword-only.

        Examples
        --------
        >>> from PySide6.QtGui import QImage
        >>> chart = _Chart("Speed")
        >>> chart.resize(400, 300)
        >>> image = QImage(
        ...     400, 300, QImage.Format.Format_ARGB32
        ... )
        >>> image.fill(QColor("white"))
        >>> painter = QPainter(image)
        >>> chart._message(
        ...     painter, text="Nothing to show."
        ... )
        >>> painter.end()
        True
        """
        p.setPen(self._soft())
        p.drawText(
            self._plot(),
            Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
            text,
        )

    def _value_axis(
        self,
        p: QPainter,
        *,
        ticks: Sequence[float],
        top: float,
        fmt: Callable[[float], str],
    ) -> None:
        """
        Draw the horizontal grid lines and the value labels down the
        left.

        Parameters
        ----------
        p : QPainter
            The painter to draw with.
        ticks : sequence of float
            The values to mark. Keyword-only.
        top : float
            The value at the top of the plot area. Keyword-only.
        fmt : callable
            Turns a value into its label. Keyword-only.

        Examples
        --------
        >>> from PySide6.QtGui import QImage
        >>> chart = _Chart("Speed")
        >>> chart.resize(400, 300)
        >>> image = QImage(
        ...     400, 300, QImage.Format.Format_ARGB32
        ... )
        >>> image.fill(QColor("white"))
        >>> painter = QPainter(image)
        >>> chart._value_axis(
        ...     painter,
        ...     ticks=[0, 5, 10],
        ...     top=10,
        ...     fmt=lambda v: f"{v:g}",
        ... )
        >>> painter.end()
        True
        """
        plot = self._plot()
        small = QFont(self.font())
        small.setPointSizeF(max(small.pointSizeF() - 1, 7))
        p.setFont(small)
        for t in ticks:
            y = plot.bottom() - plot.height() * t / top
            p.setPen(QPen(self._grid(), 1))
            p.drawLine(
                QPointF(plot.left(), round(y) + 0.5),
                QPointF(plot.right(), round(y) + 0.5),
            )
            p.setPen(self._soft())
            p.drawText(
                QRectF(
                    0,
                    y - 8,
                    self.LEFT - 6,
                    16,
                ),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                fmt(t),
            )
        p.setFont(self.font())

    def _category_axis(
        self,
        p: QPainter,
        *,
        centers: Sequence[float],
        labels: Sequence[str],
    ) -> None:
        """
        Label some of the positions along the bottom, skipping as many
        as needed so none overlap.

        Parameters
        ----------
        p : QPainter
            The painter to draw with.
        centers : sequence of float
            The x position of each label's center. Keyword-only.
        labels : sequence of str
            The labels. The newest (last) is always drawn. Keyword-only.

        Examples
        --------
        >>> from PySide6.QtGui import QImage
        >>> chart = _Chart("Speed")
        >>> chart.resize(400, 300)
        >>> image = QImage(
        ...     400, 300, QImage.Format.Format_ARGB32
        ... )
        >>> image.fill(QColor("white"))
        >>> painter = QPainter(image)
        >>> chart._category_axis(
        ...     painter,
        ...     centers=[100.0, 200.0, 300.0],
        ...     labels=["Mon", "Tue", "Wed"],
        ... )
        >>> painter.end()
        True
        """
        if not labels:
            return
        small = QFont(self.font())
        small.setPointSizeF(max(small.pointSizeF() - 1, 7))
        p.setFont(small)
        p.setPen(self._soft())
        widest = max(p.fontMetrics().horizontalAdvance(s) for s in labels) + 10
        every = max(
            1,
            math.ceil(widest / max(self._plot().width() / len(labels), 1)),
        )
        for i in range(
            len(labels) - 1,
            -1,
            -every,
        ):  # count back from the latest, so the newest label is always there
            label_box = QRectF(
                centers[i] - widest / 2,
                self._plot().bottom() + 5,
                widest,
                16,
            )
            p.drawText(label_box, Qt.AlignmentFlag.AlignCenter, labels[i])
        p.setFont(self.font())

    def _hover(
        self,
        event: QMouseEvent,
        *,
        centers: Sequence[float],
        texts: Sequence[str],
    ) -> None:
        """
        Show a tooltip for the position nearest the pointer, or hide it
        when the pointer is outside the plot.

        Parameters
        ----------
        event : QMouseEvent
            The mouse move.
        centers : sequence of float
            The x position of each item. Keyword-only.
        texts : sequence of str
            The tooltip for each item. Keyword-only.

        Examples
        --------
        >>> from PySide6.QtCore import QEvent
        >>> from PySide6.QtGui import QMouseEvent
        >>> chart = _Chart("Speed")
        >>> chart.resize(400, 300)
        >>> point = QPointF(100, 100)
        >>> event_ = QMouseEvent(
        ...     QEvent.Type.MouseMove,
        ...     point,
        ...     point,
        ...     Qt.MouseButton.NoButton,
        ...     Qt.MouseButton.NoButton,
        ...     Qt.KeyboardModifier.NoModifier,
        ... )
        >>> chart._hover(
        ...     event_,
        ...     centers=[100.0, 200.0],
        ...     texts=["First", "Second"],
        ... )
        """
        if not centers:
            return
        x = event.position().x()
        i = min(range(len(centers)), key=lambda k: abs(centers[k] - x))
        if (
            self._plot()
            .adjusted(
                -4,
                -4,
                4,
                4,
            )
            .contains(event.position())
        ):
            QToolTip.showText(event.globalPosition().toPoint(), texts[i], self)
        else:
            QToolTip.hideText()


class StackedBarChart(_Chart):
    """
    Questions per period, the first-try right ones in green with the
    missed ones stacked above in red.

    Attributes
    ----------
    right : list of int
        Questions right on the first try, per period.
    wrong : list of int
        Questions missed, per period.

    Examples
    --------
    >>> chart = StackedBarChart(
    ...     "Questions answered per day"
    ... )
    >>> chart.set_data(
    ...     ["Mon", "Tue", "Wed"],
    ...     right=[3, 0, 5],
    ...     wrong=[1, 2, 0],
    ... )
    >>> chart.labels
    ['Mon', 'Tue', 'Wed']
    """

    def __init__(
        self,
        title: str,
        *,
        header_control: QWidget | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """
        Create an empty chart.

        Parameters
        ----------
        title : str
            Drawn at the top left.
        header_control : QWidget or None, default None
            Optional control at the right edge of the chart title row.
            Keyword-only.
        parent : QWidget or None, default None
            The widget that owns the chart. Keyword-only.

        Examples
        --------
        >>> StackedBarChart("Questions").right
        []
        """
        super().__init__(title, parent=parent)
        self._heading = (
            self._add_header(header_control)
            if header_control is not None
            else None
        )
        self.right: list[int] = []
        self.wrong: list[int] = []

    def set_data(
        self,
        labels: Sequence[str],
        *,
        right: Sequence[int],
        wrong: Sequence[int],
    ) -> None:
        """
        Show a count of right and missed questions for each period.

        Parameters
        ----------
        labels : sequence of str
            The label of each period.
        right : sequence of int
            Questions right on the first try in each period.
            Keyword-only.
        wrong : sequence of int
            Questions missed in each period. Keyword-only.

        Examples
        --------
        >>> chart = StackedBarChart("Questions")
        >>> chart.set_data(
        ...     ["a", "b"], right=[2, 0], wrong=[0, 4]
        ... )
        >>> chart.right, chart.wrong
        ([2, 0], [0, 4])
        """
        if self._heading is not None:
            self._heading.setText(self.title)
        self.labels, self.right, self.wrong = (
            list(labels),
            list(right),
            list(wrong),
        )
        self.update()

    def _plot(self) -> QRectF:
        """
        Reserve space above the bars for the title and its optional
        control.

        Returns
        -------
        QRectF
            The plot area below the header, including any wrapped title
            lines.

        Examples
        --------
        >>> StackedBarChart("Questions")._plot().top()
        34.0
        """
        plot = super()._plot()
        if self._heading is not None:
            plot.setTop(max(plot.top(), self._heading.geometry().bottom() + 8))
        return plot

    def _centers(self) -> list[float]:
        """
        Return the x position of the middle of each period's bar.

        Returns
        -------
        list of float
            One per label, spread evenly across the plot area.

        Examples
        --------
        >>> chart = StackedBarChart("Questions")
        >>> chart.resize(400, 300)
        >>> chart.set_data(
        ...     ["a", "b"], right=[1, 1], wrong=[0, 0]
        ... )
        >>> [round(x) for x in chart._centers()]
        [127, 301]
        """
        plot, n = self._plot(), max(len(self.labels), 1)
        return [
            plot.left() + plot.width() * (i + 0.5) / n
            for i in range(len(self.labels))
        ]

    def paintEvent(self, _: QPaintEvent) -> None:
        """
        Draw the axes and a bar for each period, or a message when no
        questions were answered.

        Parameters
        ----------
        _ : QPaintEvent
            The paint request; the whole widget is always redrawn.

        Examples
        --------
        >>> chart = StackedBarChart("Questions")
        >>> chart.resize(400, 300)
        >>> chart.set_data(
        ...     ["a", "b"], right=[3, 1], wrong=[1, 0]
        ... )
        >>> chart.grab().isNull()
        False
        """
        p = QPainter(self)
        if self._heading is None:
            self._frame(p)
        else:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
        totals = [r + w for r, w in zip(self.right, self.wrong)]
        if not any(totals):
            self._message(p, text=self.empty)
            return
        ticks = nice_ticks(max(totals))
        top = ticks[-1]
        self._value_axis(
            p,
            ticks=ticks,
            top=top,
            fmt=lambda v: f"{v:g}",
        )
        plot, n = self._plot(), len(self.labels)
        slot = plot.width() / n
        bar = min(max(slot * 0.68, 2.0), 38.0)
        centers = self._centers()
        p.setPen(Qt.PenStyle.NoPen)
        for i, (cx, r, w) in enumerate(zip(centers, self.right, self.wrong)):
            h_right, h_wrong = plot.height() * r / top, plot.height() * w / top
            if r:
                p.setBrush(self._tone(i, color=GOOD))
                p.drawRoundedRect(
                    QRectF(
                        cx - bar / 2,
                        plot.bottom() - h_right,
                        bar,
                        h_right,
                    ),
                    2,
                    2,
                )
            if w:
                p.setBrush(self._tone(i, color=BAD))
                p.drawRoundedRect(
                    QRectF(
                        cx - bar / 2,
                        plot.bottom() - h_right - h_wrong,
                        bar,
                        h_wrong,
                    ),
                    2,
                    2,
                )
        self._category_axis(p, centers=centers, labels=self.labels)

    def _item_at(self, pos: QPointF) -> int | None:
        """
        Return the period whose column the point is in, if anything was
        answered in it.

        Parameters
        ----------
        pos : QPointF
            The position in the widget.

        Returns
        -------
        int or None
            The period's index, or None if the point is outside the plot
            or the period is empty.

        Examples
        --------
        >>> chart = StackedBarChart("Questions")
        >>> chart.resize(400, 300)
        >>> chart.set_data(
        ...     ["a", "b"], right=[3, 0], wrong=[1, 0]
        ... )
        >>> area = chart._plot()
        >>> y = area.center().y()
        >>> (
        ...     chart._item_at(
        ...         QPointF(area.left() + 5, y)
        ...     ),
        ...     chart._item_at(
        ...         QPointF(area.right() - 5, y)
        ...     ),
        ... )
        (0, None)
        >>> chart._item_at(
        ...     QPointF(5, 5)
        ... ) is None  # outside the plot
        True
        """
        i = self._column_at(pos)
        return i if i is not None and self.right[i] + self.wrong[i] else None

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """
        Explain the bar under the pointer in a tooltip.

        Parameters
        ----------
        event : QMouseEvent
            The mouse move.

        Examples
        --------
        >>> from PySide6.QtCore import QEvent
        >>> from PySide6.QtGui import QMouseEvent
        >>> chart = StackedBarChart("Questions")
        >>> chart.resize(400, 300)
        >>> chart.set_data(
        ...     ["Mon", "Tue"],
        ...     right=[3, 1],
        ...     wrong=[1, 0],
        ... )
        >>> point = QPointF(
        ...     chart._centers()[0],
        ...     chart._plot().center().y(),
        ... )
        >>> chart.mouseMoveEvent(
        ...     QMouseEvent(
        ...         QEvent.Type.MouseMove,
        ...         point,
        ...         point,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...     )
        ... )
        """
        self._track(event)
        self._hover(
            event,
            centers=self._centers(),
            texts=[
                f"{lab}"
                "\n"
                f"{r + w}"
                " question"
                f"{('s' if r + w != 1 else '')}"
                ": "
                f"{r}"
                " right on the first try, "
                f"{w}"
                " missed"
                for lab, r, w in zip(self.labels, self.right, self.wrong)
            ],
        )


class LineChart(_Chart):
    """
    A value per period joined by a line.

    Periods with no answers leave a gap rather than a zero.

    Attributes
    ----------
    fmt : callable
        Turns a value into its label, for the axis and the tooltip.
    fixed_top : float or None
        The value at the top of the plot; the largest value, rounded up,
        if None.
    connect_gaps : bool
        Draw a dotted line across periods with no value.
    values : list of float or None
        The value of each period, or None for a gap.

    Examples
    --------
    >>> chart = LineChart(
    ...     "Right on the first try",
    ...     fmt=lambda v: f"{v:.0f}%",
    ...     fixed_top=100,
    ... )
    >>> chart.set_data(
    ...     ["Mon", "Tue", "Wed"],
    ...     values=[40.0, None, 80.0],
    ... )
    >>> chart.values
    [40.0, None, 80.0]
    """

    def __init__(
        self,
        title: str,
        *,
        fmt: Callable[[float], str],
        fixed_top: float | None = None,
        connect_gaps: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        """
        Create an empty chart.

        Parameters
        ----------
        title : str
            Drawn at the top left.
        fmt : callable
            Turns a value into its label. Keyword-only.
        fixed_top : float or None, default None
            The value at the top of the plot (such as 100 for a
            percentage); the largest value, rounded up, if None.
            Keyword-only.
        connect_gaps : bool, default False
            Draw dotted connections across missing values. Keyword-only.
        parent : QWidget or None, default None
            The widget that owns the chart. Keyword-only.

        Examples
        --------
        >>> LineChart(
        ...     "Speed", fmt=lambda v: f"{v:.1f} s"
        ... ).fixed_top is None
        True
        """
        super().__init__(title, parent=parent)
        self.fmt, self.fixed_top = fmt, fixed_top
        self.connect_gaps = connect_gaps
        self.values: list[float | None] = []

    def set_data(
        self,
        labels: Sequence[str],
        *,
        values: Sequence[float | None],
    ) -> None:
        """
        Show a value for each period.

        Parameters
        ----------
        labels : sequence of str
            The label of each period.
        values : sequence of float or None
            The value of each period; None leaves a gap. Keyword-only.

        Examples
        --------
        >>> chart = LineChart(
        ...     "Speed", fmt=lambda v: f"{v:.1f} s"
        ... )
        >>> chart.set_data(
        ...     ["a", "b"], values=[2.5, None]
        ... )
        >>> chart.labels
        ['a', 'b']
        """
        self.labels, self.values = list(labels), list(values)
        self.update()

    def _centers(self) -> list[float]:
        """
        Return the x position of each period's point.

        Returns
        -------
        list of float
            One per label, spread evenly across the plot area.

        Examples
        --------
        >>> chart = LineChart("Speed", fmt=str)
        >>> chart.resize(400, 300)
        >>> chart.set_data(
        ...     ["a", "b"], values=[1.0, 2.0]
        ... )
        >>> [round(x) for x in chart._centers()]
        [127, 301]
        """
        plot, n = self._plot(), len(self.labels)
        return [plot.left() + plot.width() * (i + 0.5) / n for i in range(n)]

    def _top_and_ticks(self) -> tuple[float, list[float]]:
        """
        Return the value at the top of the plot and the ticks to mark.

        Returns
        -------
        tuple of (float, list of float)
            The fixed top with a tick every quarter of it, or the round
            tick just above the largest value.

        Examples
        --------
        >>> chart = LineChart(
        ...     "Right on the first try",
        ...     fmt=str,
        ...     fixed_top=100,
        ... )
        >>> chart._top_and_ticks()
        (100, [0.0, 25.0, 50.0, 75.0, 100.0])
        """
        if self.fixed_top:
            step = self.fixed_top / 4
            return self.fixed_top, [step * i for i in range(5)]
        ticks = nice_ticks(max(v for v in self.values if v is not None))
        return ticks[-1], ticks

    def paintEvent(self, _: QPaintEvent) -> None:
        """
        Draw the axes, connections and a dot for each recorded value.

        Parameters
        ----------
        _ : QPaintEvent
            The paint request; the whole widget is always redrawn.

        Examples
        --------
        >>> chart = LineChart(
        ...     "Speed", fmt=lambda v: f"{v:.1f} s"
        ... )
        >>> chart.resize(400, 300)
        >>> chart.set_data(
        ...     ["a", "b", "c"], values=[2.0, None, 3.0]
        ... )
        >>> chart.grab().isNull()
        False
        """
        p = QPainter(self)
        self._frame(p)
        present = [v for v in self.values if v is not None]
        if not present:
            self._message(p, text=self.empty)
            return
        top, ticks = self._top_and_ticks()
        self._value_axis(
            p,
            ticks=ticks,
            top=top,
            fmt=self.fmt,
        )
        plot, centers = self._plot(), self._centers()
        points = [
            (i, QPointF(cx, plot.bottom() - plot.height() * min(v, top) / top))
            for i, (cx, v) in enumerate(zip(centers, self.values))
            if v is not None
        ]
        accent = self.palette().color(QPalette.ColorRole.Highlight)
        faint = QColor(accent)
        if self.hovered is not None or self.selected is not None:
            faint.setAlphaF(
                DIM_OPACITY,
            )  # the line steps back so the point being pointed at stands out
        solid = QPen(
            faint,
            2.2,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
        )
        dotted = QPen(solid)
        dotted.setStyle(Qt.PenStyle.DotLine)
        for (left, start), (right, end) in pairwise(points):
            if right == left + 1:
                p.setPen(solid)
            elif self.connect_gaps:
                p.setPen(dotted)
            else:
                continue
            p.drawLine(start, end)

        p.setPen(QPen(self.palette().color(QPalette.ColorRole.Base), 1.5))
        radius = 3.6 if len(self.labels) <= 40 else 2.4
        for i, pt in points:
            p.setBrush(self._tone(i, color=accent))
            grown = (
                radius * 1.4 if i in (self.hovered, self.selected) else radius
            )
            p.drawEllipse(pt, grown, grown)
        self._category_axis(p, centers=centers, labels=self.labels)

    def _item_at(self, pos: QPointF) -> int | None:
        """
        Return the period whose column the point is in, if anything was
        answered in it.

        Parameters
        ----------
        pos : QPointF
            The position in the widget.

        Returns
        -------
        int or None
            The period's index, or None if the point is outside the plot
            or the period is empty.

        Examples
        --------
        >>> chart = LineChart("Speed", fmt=str)
        >>> chart.resize(400, 300)
        >>> chart.set_data(
        ...     ["a", "b"], values=[3.0, None]
        ... )
        >>> area = chart._plot()
        >>> y = area.center().y()
        >>> (
        ...     chart._item_at(
        ...         QPointF(area.left() + 5, y)
        ...     ),
        ...     chart._item_at(
        ...         QPointF(area.right() - 5, y)
        ...     ),
        ... )
        (0, None)
        >>> chart._item_at(
        ...     QPointF(5, 5)
        ... ) is None  # outside the plot
        True
        """
        i = self._column_at(pos)
        return i if i is not None and self.values[i] is not None else None

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """
        Say what the value under the pointer is in a tooltip.

        Parameters
        ----------
        event : QMouseEvent
            The mouse move.

        Examples
        --------
        >>> from PySide6.QtCore import QEvent
        >>> from PySide6.QtGui import QMouseEvent
        >>> chart = LineChart(
        ...     "Speed", fmt=lambda v: f"{v:.1f} s"
        ... )
        >>> chart.resize(400, 300)
        >>> chart.set_data(
        ...     ["a", "b"], values=[2.0, 3.0]
        ... )
        >>> point = QPointF(
        ...     chart._centers()[0],
        ...     chart._plot().center().y(),
        ... )
        >>> chart.mouseMoveEvent(
        ...     QMouseEvent(
        ...         QEvent.Type.MouseMove,
        ...         point,
        ...         point,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...     )
        ... )
        """
        self._track(event)
        missing = "no plotted value" if self.connect_gaps else "no answers"
        self._hover(
            event,
            centers=self._centers(),
            texts=[
                f"{lab}\n{self.fmt(v) if v is not None else missing}"
                for lab, v in zip(self.labels, self.values)
            ],
        )


class ResponseTimeFitChart(_Chart):
    """
    Observed and fitted cumulative shares of first-answer times.

    Examples
    --------
    >>> chart = ResponseTimeFitChart()
    >>> chart.set_sample(ResponseTimes((1000, 2000), 15, 15))
    >>> chart.fit is not None
    True
    """

    RIGHT = 44

    def __init__(self) -> None:
        """
        Create an empty cumulative plot with a percentage axis.

        Examples
        --------
        >>> ResponseTimeFitChart().fit is None
        True
        """
        super().__init__(
            "Answers completed by time",
            empty="A fit needs at least two different timed answers.",
        )
        self.times: tuple[int, ...] = ()
        self.fit: NormalDist | None = None
        self.setAccessibleName("Observed and fitted response times")

    def set_sample(self, sample: ResponseTimes) -> None:
        """
        Fit the selected exercise's rolling sample and redraw it.

        Parameters
        ----------
        sample : ResponseTimes
            The exercise's eligible answer times, in milliseconds.

        Examples
        --------
        >>> chart = ResponseTimeFitChart()
        >>> chart.set_sample(ResponseTimes((3000, 3000), 15, 15))
        >>> chart.times, chart.fit
        ((3000, 3000), None)
        """
        self.times = sample.times
        self.fit = sample.lognormal_fit()
        self.update()

    def paintEvent(self, _: QPaintEvent) -> None:
        """
        Draw the observed steps and fitted cumulative curve.

        Parameters
        ----------
        _ : QPaintEvent
            The paint request.

        Examples
        --------
        >>> chart = ResponseTimeFitChart()
        >>> chart.set_sample(ResponseTimes((1000, 2000), 15, 15))
        >>> chart.grab().isNull()
        False
        """
        painter = QPainter(self)
        self._frame(painter)
        if self.fit is None:
            self._message(painter, text=self.empty)
            return
        self._value_axis(
            painter,
            ticks=(0, 25, 50, 75, 100),
            top=100,
            fmt=lambda v: f"{v:g}%",
        )
        plot = self._plot()
        first = math.log(self.times[0] / 1000)
        last = math.log(self.times[-1] / 1000)
        padding = (last - first) * 0.08
        low, high = first - padding, last + padding

        def x_at(log_seconds: float) -> float:
            """
            Map log seconds to the chart.

            Parameters
            ----------
            log_seconds : float
                Natural logarithm of elapsed seconds.

            Returns
            -------
            float
                Horizontal position in widget coordinates.

            Examples
            --------
            Equal time ratios span equal horizontal distances.
            """
            return plot.left() + plot.width() * (log_seconds - low) / (
                high - low
            )

        y = plot.bottom()
        observed = QPainterPath(plot.bottomLeft())
        for i, ms in enumerate(self.times, start=1):
            x = x_at(math.log(ms / 1000))
            observed.lineTo(x, y)
            y = plot.bottom() - plot.height() * i / len(self.times)
            observed.lineTo(x, y)
        observed.lineTo(plot.topRight())
        painter.setPen(QPen(self._ink(), 1.5))
        painter.drawPath(observed)

        curve = QPainterPath()
        steps = math.ceil(plot.width())
        for i in range(steps + 1):
            fraction = i / steps
            log_seconds = low + (high - low) * fraction
            point = QPointF(
                plot.left() + fraction * plot.width(),
                plot.bottom() - self.fit.cdf(log_seconds) * plot.height(),
            )
            if i == 0:
                curve.moveTo(point)
            else:
                curve.lineTo(point)
        accent = self.palette().color(QPalette.ColorRole.Highlight)
        painter.setPen(QPen(accent, 2.2, Qt.PenStyle.DashLine))
        painter.drawPath(curve)
        ticks = (first, (first + last) / 2, last)
        self._category_axis(
            painter,
            centers=[x_at(tick) for tick in ticks],
            labels=[f"{math.exp(tick):.4g} s" for tick in ticks],
        )


class HBarChart(_Chart):
    """
    One bar per name, on a fixed 0-100 scale, each with its value at the
    end.

    Attributes
    ----------
    ROW : int
        The height of each bar's row, in pixels.
    rows : list of tuple of (str, float, str)
        For each bar, its name, its value from 0 to 100 and the text
        shown at its end.

    Examples
    --------
    >>> chart = HBarChart(
    ...     "Right on the first try, by exercise"
    ... )
    >>> chart.set_data(
    ...     [
    ...         ("Intervals", 77.0, "77%  ·  52 q"),
    ...         ("Chords", 88.0, "88%  ·  48 q"),
    ...     ]
    ... )
    >>> len(chart.rows)
    2
    """

    ROW = 26

    def __init__(
        self,
        title: str,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Create an empty chart.

        Parameters
        ----------
        title : str
            Drawn at the top left.
        parent : QWidget or None, default None
            The widget that owns the chart. Keyword-only.

        Examples
        --------
        >>> HBarChart("By exercise").rows
        []
        """
        super().__init__(title, parent=parent)
        self.rows: list[tuple[str, float, str]] = []

    def set_data(self, rows: Sequence[tuple[str, float, str]]) -> None:
        """
        Show a bar for each name, and make the chart tall enough for
        them.

        Parameters
        ----------
        rows : sequence of tuple of (str, float, str)
            Each bar's name, its value from 0 to 100, and the text shown
            at the end of the bar.

        Examples
        --------
        >>> chart = HBarChart("By exercise")
        >>> chart.set_data(
        ...     [
        ...         (f"Exercise {i}", 50.0, "50%")
        ...         for i in range(10)
        ...     ]
        ... )
        >>> chart.minimumHeight()
        306
        """
        self.rows = list(rows)
        self.setMinimumHeight(
            max(px(190), self.TOP + px(12) + self.ROW * len(self.rows)),
        )
        self.update()

    def paintEvent(self, _: QPaintEvent) -> None:
        """
        Draw a bar with its name and value for each row, or a message
        when there are none.

        Parameters
        ----------
        _ : QPaintEvent
            The paint request; the whole widget is always redrawn.

        Examples
        --------
        >>> chart = HBarChart("By exercise")
        >>> chart.resize(400, 300)
        >>> chart.set_data([("Intervals", 77.0, "77%")])
        >>> chart.grab().isNull()
        False
        """
        p = QPainter(self)
        self._frame(p)
        if not self.rows:
            self._message(p, text=self.empty)
            return
        label_w = min(
            max(p.fontMetrics().horizontalAdvance(n) for n, _, _ in self.rows)
            + 12,
            self.width() * 0.45,
        )
        value_w = (
            max(p.fontMetrics().horizontalAdvance(t) for _, _, t in self.rows)
            + 10
        )
        x0, x1 = label_w, self.width() - value_w - 8
        for i, (name, value, text) in enumerate(self.rows):
            y = self.TOP + i * self.ROW
            p.setPen(self._tone(i, color=self._ink()))
            p.drawText(
                QRectF(
                    0,
                    y,
                    label_w - 8,
                    self.ROW - 6,
                ),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                p.fontMetrics().elidedText(
                    name,
                    Qt.TextElideMode.ElideRight,
                    int(label_w - 8),
                ),
            )
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self._grid())
            p.drawRoundedRect(
                QRectF(
                    x0,
                    y + 4,
                    x1 - x0,
                    self.ROW - 14,
                ),
                4,
                4,
            )
            p.setBrush(
                self._tone(
                    i,
                    color=self.palette().color(QPalette.ColorRole.Highlight),
                ),
            )
            p.drawRoundedRect(
                QRectF(
                    x0,
                    y + 4,
                    max((x1 - x0) * value / 100, 3),
                    self.ROW - 14,
                ),
                4,
                4,
            )
            p.setPen(self._tone(i, color=self._soft()))
            p.drawText(
                QRectF(
                    x1 + 6,
                    y,
                    value_w,
                    self.ROW - 6,
                ),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                text,
            )

    def _item_at(self, pos: QPointF) -> int | None:
        """
        Return the row the point is on.

        Parameters
        ----------
        pos : QPointF
            The position in the widget.

        Returns
        -------
        int or None
            The row's index, or None if the point is above the first row
            or below the last.

        Examples
        --------
        >>> chart = HBarChart("By exercise")
        >>> chart.set_data(
        ...     [("A", 50.0, "50%"), ("B", 80.0, "80%")]
        ... )
        >>> (
        ...     chart._item_at(
        ...         QPointF(
        ...             10, chart.TOP + chart.ROW * 1.5
        ...         )
        ...     ),
        ...     chart._item_at(
        ...         QPointF(10, chart.TOP - 5)
        ...     )
        ...     is None,
        ... )
        (1, True)
        """
        i = int((pos.y() - self.TOP) // self.ROW)
        return i if pos.y() >= self.TOP and 0 <= i < len(self.rows) else None

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """
        Highlight the row under the pointer.

        Parameters
        ----------
        event : QMouseEvent
            The mouse move.

        Examples
        --------
        >>> from PySide6.QtCore import QEvent
        >>> chart = HBarChart("By exercise")
        >>> chart.set_data([("A", 50.0, "50%")])
        >>> point = QPointF(
        ...     10, chart.TOP + chart.ROW / 2
        ... )
        >>> chart.mouseMoveEvent(
        ...     QMouseEvent(
        ...         QEvent.Type.MouseMove,
        ...         point,
        ...         point,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...     )
        ... )
        >>> chart.hovered
        0
        """
        self._track(event)


class HeatmapChart(_Chart):
    """
    A calendar of reviews: a column per week (Monday to Sunday), a
    square per day, darker the more questions.

    Attributes
    ----------
    LEVELS : int
        The number of shades above "none".
    counts : dict of date to int
        Questions answered on each day that had any.
    today : date
        The last day shown.
    weeks : int
        How many weeks are shown, counting this one.

    Examples
    --------
    >>> chart = HeatmapChart("Reviews")
    >>> chart.set_data(
    ...     {date(2026, 11, 13): 12},
    ...     today=date(2026, 11, 13),
    ... )
    >>> chart.counts
    {datetime.date(2026, 11, 13): 12}
    """

    LEVELS = 4  # shades above "none"
    LEFT, TOP, BOTTOM = 34, 44, 30

    def __init__(
        self,
        title: str,
        *,
        parent: QWidget | None = None,
    ) -> None:
        """
        Create an empty calendar for the last 53 weeks.

        Parameters
        ----------
        title : str
            Drawn at the top left.
        parent : QWidget or None, default None
            The widget that owns the chart. Keyword-only.

        Examples
        --------
        >>> HeatmapChart("Reviews").weeks
        53
        """
        super().__init__(title, parent=parent)
        self.month_button = QToolButton()
        self.month_button.setProperty("arrowButton", True)
        self.month_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.month_button.setIconSize(QSize(px(22), px(22)))
        self.month_button.setCheckable(True)
        self._set_month_action(False)
        self._heading = self._add_header(self.month_button)
        self._slide = QVariantAnimation(self)
        self._slide.setStartValue(0.0)
        self._slide.setEndValue(1.0)
        self._slide.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._slide.valueChanged.connect(lambda _: self.update())
        self.month_button.toggled.connect(self._toggle_months)
        self.set_data({}, today=date.today())

    def _set_month_action(self, split: bool) -> None:
        """
        Show the direction and name of the next layout change.

        Parameters
        ----------
        split : bool
            Whether the months are currently separated.

        Examples
        --------
        The separated view offers inward arrows to close the gaps.
        """
        action = "Close month gaps" if split else "Split by month"
        self.month_button.setToolTip(action)
        self.month_button.setAccessibleName(action)
        icons.set_svg_icon(
            self.month_button,
            icons.COLLAPSE_MONTHS if split else icons.EXPAND_MONTHS,
        )

    def _toggle_months(self, split: bool) -> None:
        """
        Move the days from their current positions to the chosen layout.

        Parameters
        ----------
        split : bool
            Whether adjacent months should have separate columns.

        Examples
        --------
        Pressing the toggle again during the slide reverses the motion.
        """
        self._set_month_action(split)
        progress = self._slide.currentValue()
        self._slide.stop()
        self._slide.setStartValue(progress)
        self._slide.setEndValue(float(split))
        self._slide.setDuration(round(250 * abs(float(split) - progress)))
        motion.play(self._slide)

    def set_data(
        self,
        counts: dict[date, int],
        *,
        today: date,
        weeks: int = 53,
    ) -> None:
        """
        Show how many questions were answered on each day.

        Parameters
        ----------
        counts : dict of date to int
            Questions answered on each day that had any.
        today : date
            The last day to show. Keyword-only.
        weeks : int, default 53
            How many weeks to show, counting this one. Keyword-only.

        Examples
        --------
        >>> chart = HeatmapChart("Reviews")
        >>> chart.set_data(
        ...     {}, today=date(2026, 11, 13), weeks=26
        ... )
        >>> chart.weeks
        26
        """
        self.counts, self.today, self.weeks = dict(counts), today, weeks
        busy = sorted(counts.values())
        self._busy_count = (
            max(1, busy[int(0.9 * (len(busy) - 1))]) if busy else 1
        )
        self._month_offsets: list[float] = []
        extra = 0.0
        first = self.first_day()
        for index in range((today - first).days + 1):
            day = first + timedelta(days=index)
            if index and day.day == 1:
                # A week spanning two months needs a column in each.
                extra += 0.5 + (day.weekday() != 0)
            self._month_offsets.append(extra)
        self.update()

    def first_day(self) -> date:
        """
        Return the first day shown: the Monday that starts the first
        week.

        Returns
        -------
        date
            A Monday.

        Examples
        --------
        >>> chart = HeatmapChart("Reviews")
        >>> chart.set_data({}, today=date(2026, 11, 13))
        >>> (
        ...     chart.first_day(),
        ...     chart.first_day().weekday(),
        ... )
        (datetime.date(2025, 11, 10), 0)
        """
        return self.today - timedelta(
            days=self.today.weekday() + 7 * (self.weeks - 1),
        )

    def level(self, count: int) -> int:
        """
        Return how dark a day's square is.

        Parameters
        ----------
        count : int
            Questions answered that day.

        Returns
        -------
        int
            0 for no questions, otherwise 1 to `LEVELS` by how the day
            compares with the busiest. The scale is in quarters of the
            90th-percentile day, so one huge day does not flatten
            everything else.

        Examples
        --------
        >>> chart = HeatmapChart("Reviews")
        >>> chart.set_data(
        ...     {
        ...         date(2026, 11, 13): 40,
        ...         date(2026, 11, 12): 20,
        ...         date(2026, 11, 11): 1,
        ...     },
        ...     today=date(2026, 11, 13),
        ... )
        >>> (
        ...     chart.level(0),
        ...     chart.level(1),
        ...     chart.level(40),
        ... )
        (0, 1, 4)
        """
        if count <= 0:
            return 0
        return min(
            self.LEVELS,
            max(1, math.ceil(self.LEVELS * count / self._busy_count)),
        )

    def _column(self, index: int) -> float:
        """
        Locate a day horizontally as the months slide apart.

        Parameters
        ----------
        index : int
            Days since the first Monday in the grid.

        Returns
        -------
        float
            Horizontal position in cell widths.

        Examples
        --------
        The first Monday always occupies column zero.
        """
        return (
            index // 7
            + self._slide.currentValue() * self._month_offsets[index]
        )

    def _grid_top(self) -> float:
        """
        Reserve space for the header and month names.

        Returns
        -------
        float
            The top of the first weekday row.

        Examples
        --------
        A wrapped title leaves more space above the calendar.
        """
        button = self.month_button.sizeHint()
        title_width = max(
            1,
            self.width() - self.RIGHT - button.width() - px(8),
        )
        header = max(
            self._heading.heightForWidth(title_width),
            button.height(),
        )
        return max(self.TOP, header + px(20))

    def _cell(self) -> float:
        """
        Return the size of one day's square.

        Returns
        -------
        float
            The pitch that fits all columns and seven rows, in pixels.

        Examples
        --------
        >>> chart = HeatmapChart("Reviews")
        >>> chart.resize(2000, 250)
        >>> chart._cell()
        18.0
        """
        columns = self._column(len(self._month_offsets) - 1) + 1
        return max(
            1.0,
            min(
                float(px(18)),
                (self.width() - 2 * self.LEFT) / columns,
                (self.height() - self._grid_top() - self.BOTTOM) / 7,
            ),
        )

    def _origin(self) -> tuple[float, float]:
        """
        Return where the top left square is drawn.

        Returns
        -------
        tuple of (float, float)
            Its x and y position, in pixels.

        Examples
        --------
        >>> chart = HeatmapChart("Reviews")
        >>> round(chart._origin()[0]) >= chart.LEFT
        True
        """
        columns = self._column(len(self._month_offsets) - 1) + 1
        return (self.width() - columns * self._cell()) / 2, self._grid_top()

    def _shade(self, level: int) -> QColor:
        """
        Return the color of a square.

        Parameters
        ----------
        level : int
            0 for no questions, up to `LEVELS` for the busiest days.

        Returns
        -------
        QColor
            The grid color for 0, otherwise a green that deepens with
            the level.

        Examples
        --------
        >>> chart = HeatmapChart("Reviews")
        >>> chart._shade(0) == chart._grid()
        True
        >>> chart._shade(4).lightness() < chart._shade(
        ...     1
        ... ).lightness()
        True
        """
        base = self.palette().color(QPalette.ColorRole.Base)
        if level == 0:
            return self._grid()
        return blend(base, b=GOOD, t=0.25 + 0.75 * level / self.LEVELS)

    def day_at(self, pos: QPointF) -> date | None:
        """
        Return the day whose square is under a point.

        Parameters
        ----------
        pos : QPointF
            The position in the widget.

        Returns
        -------
        date or None
            The day, or None if the point is outside the calendar or on
            a day that has not happened yet.

        Examples
        --------
        >>> chart = HeatmapChart("Reviews")
        >>> chart.resize(760, 190)
        >>> chart.set_data({}, today=date(2026, 11, 13))
        >>> cell_, (x0_, y0_) = (
        ...     chart._cell(),
        ...     chart._origin(),
        ... )
        >>> chart.day_at(
        ...     QPointF(
        ...         x0_ + 52.5 * cell_,
        ...         y0_ + 4.5 * cell_,
        ...     )
        ... )  # the last column, Friday
        datetime.date(2026, 11, 13)
        >>> chart.day_at(
        ...     QPointF(
        ...         x0_ + 52.5 * cell_,
        ...         y0_ + 6.5 * cell_,
        ...     )
        ... ) is None  # Sunday: not yet
        True
        """
        cell, (x0, y0) = self._cell(), self._origin()
        row = math.floor((pos.y() - y0) / cell)
        if 0 <= row < 7:
            column = (pos.x() - x0) / cell
            for index in range(row, len(self._month_offsets), 7):
                start = self._column(index)
                if start <= column < start + 1:
                    return self.first_day() + timedelta(days=index)
        return None

    def paintEvent(self, _: QPaintEvent) -> None:
        """
        Draw the month and weekday labels, a square for each day, and
        the Less-More legend.

        Parameters
        ----------
        _ : QPaintEvent
            The paint request; the whole widget is always redrawn.

        Examples
        --------
        >>> chart = HeatmapChart("Reviews")
        >>> chart.resize(760, 190)
        >>> chart.set_data(
        ...     {date(2026, 11, 13): 5},
        ...     today=date(2026, 11, 13),
        ... )
        >>> chart.grab().isNull()
        False
        """
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cell, (x0, y0) = self._cell(), self._origin()
        gap = 2.0 if cell >= 8 else 1.0
        small = QFont(self.font())
        small.setPointSizeF(max(small.pointSizeF() - 1, 7))
        p.setFont(small)
        first = self.first_day()
        p.setPen(self._soft())
        label_height = p.fontMetrics().height()
        last_label_bottom = 0.0
        for row, name in ((0, "Mon"), (2, "Wed"), (4, "Fri")):
            top = y0 + (row + 0.5) * cell - label_height / 2
            if top < last_label_bottom:
                continue
            last_label_bottom = top + label_height
            label_box = QRectF(
                x0 - self.LEFT,
                top,
                self.LEFT - px(6),
                label_height,
            )
            p.drawText(
                label_box,
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                name,
            )
        month_label_end = 0.0
        p.setPen(Qt.PenStyle.NoPen)
        colors = [self._shade(level) for level in range(self.LEVELS + 1)]
        for index in range(len(self._month_offsets)):
            day = first + timedelta(days=index)
            x = x0 + self._column(index) * cell
            if index == 0 or day.day == 1:
                month = day.strftime("%b")
                width = p.fontMetrics().horizontalAdvance(month) + 1
                # A short opening month can share its only week with
                # the next month, so place its label to the left.
                label_x = x - width if index == 0 and day.day > 1 else x
                if label_x >= month_label_end:
                    p.setPen(self._soft())
                    p.drawText(
                        QRectF(label_x, y0 - px(20), width, px(16)),
                        Qt.AlignmentFlag.AlignLeft
                        | Qt.AlignmentFlag.AlignVCenter,
                        month,
                    )
                    p.setPen(Qt.PenStyle.NoPen)
                    month_label_end = label_x + width + px(3)
            square = QRectF(
                x,
                y0 + day.weekday() * cell,
                cell - gap,
                cell - gap,
            )
            p.setBrush(
                self._tone(
                    day,
                    color=colors[self.level(self.counts.get(day, 0))],
                ),
            )
            p.drawRoundedRect(square, 2, 2)
        # the legend, bottom right: Less [squares] More
        y = y0 + 7 * cell + 8
        box = 11.0
        right = self.width() - x0
        p.setPen(self._soft())
        more_w = p.fontMetrics().horizontalAdvance("More")
        p.drawText(
            QRectF(
                right - more_w,
                y - 2,
                more_w,
                16,
            ),
            Qt.AlignmentFlag.AlignVCenter,
            "More",
        )
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(self.LEVELS, -1, -1):
            p.setBrush(self._shade(i))
            p.drawRoundedRect(
                QRectF(
                    right - more_w - 6 - (self.LEVELS + 1 - i) * (box + 3) + 3,
                    y,
                    box,
                    box,
                ),
                2,
                2,
            )
        p.setPen(self._soft())
        left_edge = right - more_w - 6 - (self.LEVELS + 1) * (box + 3)
        p.drawText(
            QRectF(
                left_edge - 40,
                y - 2,
                36,
                16,
            ),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            "Less",
        )
        if not self.counts:
            p.setFont(self.font())
            p.drawText(
                QRectF(
                    x0,
                    y + 0,
                    left_edge - 50 - x0,
                    16,
                ),
                Qt.AlignmentFlag.AlignVCenter,
                self.empty,
            )

    def _item_at(self, pos: QPointF) -> date | None:
        """
        Return the day under a point, if any questions were answered on
        it.

        Parameters
        ----------
        pos : QPointF
            The position in the widget.

        Returns
        -------
        date or None
            The day, or None if the point is not on a day with answers.

        Examples
        --------
        >>> chart = HeatmapChart("Reviews")
        >>> chart.resize(760, 190)
        >>> chart.set_data(
        ...     {date(2026, 11, 13): 3},
        ...     today=date(2026, 11, 13),
        ... )
        >>> cell, (x0, y0) = (
        ...     chart._cell(),
        ...     chart._origin(),
        ... )
        >>> chart._item_at(
        ...     QPointF(
        ...         x0 + 52.5 * cell, y0 + 4.5 * cell
        ...     )
        ... )  # the 13th, a Friday, has answers
        datetime.date(2026, 11, 13)
        >>> chart._item_at(
        ...     QPointF(
        ...         x0 + 52.5 * cell, y0 + 3.5 * cell
        ...     )
        ... ) is None  # the 12th has none
        True
        """
        day = self.day_at(pos)
        return day if day is not None and self.counts.get(day, 0) > 0 else None

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """
        Say how many questions were answered on the day under the
        pointer, in a tooltip.

        Parameters
        ----------
        event : QMouseEvent
            The mouse move.

        Examples
        --------
        >>> from PySide6.QtCore import QEvent
        >>> from PySide6.QtGui import QMouseEvent
        >>> chart = HeatmapChart("Reviews")
        >>> chart.resize(760, 190)
        >>> chart.set_data(
        ...     {date(2026, 11, 13): 3},
        ...     today=date(2026, 11, 13),
        ... )
        >>> cell, (x0, y0) = (
        ...     chart._cell(),
        ...     chart._origin(),
        ... )
        >>> point = QPointF(
        ...     x0 + 52.5 * cell, y0 + 4.5 * cell
        ... )
        >>> chart.mouseMoveEvent(
        ...     QMouseEvent(
        ...         QEvent.Type.MouseMove,
        ...         point,
        ...         point,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.MouseButton.NoButton,
        ...         Qt.KeyboardModifier.NoModifier,
        ...     )
        ... )
        """
        self._track(event)
        day = self.day_at(event.position())
        if day is None:
            QToolTip.hideText()
            return
        n = self.counts.get(day, 0)
        text = (
            f"{day.strftime('%a')}"
            " "
            f"{day.strftime('%b')}"
            " "
            f"{day.day}"
            ", "
            f"{day.year}"
            "\n"
            + (f"{n} question{'s' if n != 1 else ''}" if n else "no questions")
        )
        QToolTip.showText(event.globalPosition().toPoint(), text, self)
