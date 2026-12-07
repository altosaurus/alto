"""Zoom shortcuts, workspace preview, and percentage indicator."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QAction, QKeySequence, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QGraphicsEffect, QLabel, QWidget

from alto.ui.appearance import zoom

if TYPE_CHECKING:
    from collections.abc import Callable

ZOOM_SETTLE_MS = 120
ZOOM_INDICATOR_MS = 1200


class _ZoomPreview(QGraphicsEffect):
    """
    Animate the workspace from a single frame captured by Qt during
    painting.

    Examples
    --------
    >>> preview = _ZoomPreview(
    ...     window.browser.splitter
    ... )  # doctest: +SKIP
    >>> preview.move_to(1.25)  # doctest: +SKIP
    """

    frame_ready = Signal()

    def __init__(self, workspace: QWidget) -> None:
        """
        Prepare to capture the workspace on its first paint.

        Parameters
        ----------
        workspace : QWidget
            The live workspace below the toolbar.

        Examples
        --------
        >>> preview = _ZoomPreview(
        ...     window.browser.splitter
        ... )  # doctest: +SKIP
        """
        super().__init__(workspace)
        self.frame = QPixmap()
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(90)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.setStartValue(1.0)
        self.animation.setEndValue(1.0)
        self.animation.valueChanged.connect(lambda _value: self.update())
        self.setEnabled(False)
        workspace.setGraphicsEffect(self)

    def move_to(self, scale: float) -> None:
        """
        Retarget the animation from the scale currently on screen.

        Parameters
        ----------
        scale : float
            Requested zoom divided by the zoom of the captured
            workspace.

        Examples
        --------
        >>> preview.move_to(1.25)  # doctest: +SKIP
        """
        current = self.animation.currentValue() if self.isEnabled() else 1.0
        self.setEnabled(True)
        self.animation.stop()
        self.animation.setStartValue(current)
        self.animation.setEndValue(scale)
        if self.frame.isNull():
            self.update()
        else:
            self.animation.start()

    def draw(self, painter: QPainter) -> None:
        """
        Paint the workspace at the current animation scale.

        Parameters
        ----------
        painter : QPainter
            The workspace painter supplied by Qt.

        Examples
        --------
        >>> preview.update()  # doctest: +SKIP
        """
        if self.frame.isNull():
            self.frame = self.sourcePixmap(
                mode=QGraphicsEffect.PixmapPadMode.NoPad,
            )
            self.animation.start()
            self.frame_ready.emit()
        scale = self.animation.currentValue()
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.translate(
            self.frame.deviceIndependentSize().width() * (1 - scale) / 2,
            0,
        )
        painter.scale(scale, scale)
        painter.drawPixmap(0, 0, self.frame)
        painter.restore()


class WindowZoom(QObject):
    """Keep zoom controls active across workspace rebuilds."""

    rebuild_requested = Signal()

    def __init__(
        self,
        parent: QObject,
        *,
        on_rebuild_requested: Callable[[], None] | None = None,
    ) -> None:
        """
        Connect the zoom controls and the window's rebuild handler.

        Parameters
        ----------
        parent : QObject
            Owner of the shortcuts, wheel filter, and timers.
        on_rebuild_requested : callable, optional
            Rebuild the workspace once the zoom level settles.

        Examples
        --------
        >>> owner = QWidget()
        >>> WindowZoom(owner).layout_percent == zoom.percent()
        True
        """
        super().__init__(parent)
        if on_rebuild_requested is not None:
            self.rebuild_requested.connect(on_rebuild_requested)

        self.layout_percent = zoom.percent()

        # Wait for a pause so a burst of zoom input needs one rebuild.
        self._settle_timer = self._single_shot_timer(
            interval_ms=ZOOM_SETTLE_MS,
            on_timeout=self._apply_zoom,
        )
        # Keep the final percentage visible after a zoom rebuild.
        self._indicator_timer = self._single_shot_timer(
            interval_ms=ZOOM_INDICATOR_MS,
            on_timeout=self._hide_indicator,
        )

        zoom.signals.changed.connect(self._zoom_changed)
        self.shortcuts: list[QAction] = []
        self._wheel = zoom.WheelZoom(self)
        app = QApplication.instance()
        assert isinstance(app, QApplication)
        self._wheel.follow(app)
        for name, text, shortcuts, change in (
            (
                "zoomIn",
                "Zoom In",
                [
                    *QKeySequence.keyBindings(QKeySequence.StandardKey.ZoomIn),
                    QKeySequence("Ctrl+="),
                ],
                lambda: zoom.step(1),
            ),
            (
                "zoomOut",
                "Zoom Out",
                QKeySequence.keyBindings(QKeySequence.StandardKey.ZoomOut),
                lambda: zoom.step(-1),
            ),
            (
                "zoomReset",
                "Actual Size",
                [QKeySequence("Ctrl+0")],
                self._reset_zoom,
            ),
        ):
            action = QAction(text, self)
            action.setObjectName(name)
            action.setShortcuts(shortcuts)
            action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
            action.triggered.connect(change)
            self.shortcuts.append(action)

    def _single_shot_timer(
        self,
        interval_ms: int,
        *,
        on_timeout: Callable[[], None],
    ) -> QTimer:
        """
        Create a timer owned by this controller.

        Parameters
        ----------
        interval_ms : int
            Milliseconds to wait after the most recent start.
        on_timeout : callable
            Handler to call once when the interval elapses.

        Returns
        -------
        QTimer
            Connected timer ready to start or restart.
        """
        timer = QTimer(self, singleShot=True, interval=interval_ms)
        timer.timeout.connect(on_timeout)
        return timer

    def attach(
        self,
        workspace: QWidget,
        *,
        indicator: QLabel,
    ) -> None:
        """
        Attach the new workspace and restore indicator visibility.

        Parameters
        ----------
        workspace : QWidget
            Workspace whose paint output supplies the preview.
        indicator : QLabel
            Percentage label in the new top bar.
        """
        self.layout_percent = zoom.percent()
        self.preview = _ZoomPreview(workspace)
        self.preview.frame_ready.connect(self._settle_timer.start)
        self.indicator = indicator
        indicator.setVisible(self._indicator_timer.isActive())

    def _hide_indicator(self) -> None:
        """Hide the current toolbar label when its notice expires."""
        self.indicator.hide()

    def _reset_zoom(self) -> None:
        """
        Reset the workspace and confirm actual size even when it is
        already at 100%.

        Examples
        --------
        >>> controller._reset_zoom()  # doctest: +SKIP
        """
        if not zoom.reset():
            self.indicator.show()
            self._indicator_timer.start()

    def _zoom_changed(
        self,
        percent: int,
    ) -> None:
        """
        Show the requested percentage and animate the workspace until
        input settles.

        Parameters
        ----------
        percent : int
            The newly requested zoom level.

        Examples
        --------
        >>> zoom.step(1)  # doctest: +SKIP
        """
        self.indicator.setText(f"{percent}%")
        self.indicator.show()
        self._indicator_timer.start()
        if self.indicator.window().isVisible():
            self.preview.move_to(percent / self.layout_percent)
        self._settle_timer.start()

    def _apply_zoom(self) -> None:
        """
        Draw everything again at the new zoom: the stylesheet, and the
        window with the sizes it fixes in pixels.

        Examples
        --------
        >>> controller._apply_zoom()  # doctest: +SKIP
        """
        self.preview.animation.stop()
        self.preview.setEnabled(False)
        self.preview.frame = QPixmap()
        if self.layout_percent != zoom.percent():
            self.rebuild_requested.emit()
            self.indicator.show()
            self._indicator_timer.start()
