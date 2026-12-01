"""Resizable navigation for the exercise and lesson lists."""

from PySide6.QtCore import QAbstractAnimation, Qt, QVariantAnimation, Signal
from PySide6.QtWidgets import QSplitter, QWidget

from alto.ui import motion
from alto.ui.appearance.zoom import px
from alto.ui.shell.transitions import SIDEBAR_SLIDE_MS
from alto.ui.store import int_value, store, text_value


class SidebarSplitter(QSplitter):
    """Remember the workspace layout while tiles hide the list."""

    layout_changed = Signal()
    MIN_WIDTH = 170

    def __init__(
        self,
        navigation: QWidget,
        *,
        workspace: QWidget,
        default_width: int,
    ) -> None:
        """Lay out both panes, starting on the tile grid."""
        super().__init__(Qt.Orientation.Horizontal)
        self.setHandleWidth(10)
        self._navigation = navigation
        self.addWidget(navigation)
        self.addWidget(workspace)
        self.setStretchFactor(0, 0)
        self.setStretchFactor(1, 1)
        self.setCollapsible(0, True)
        self.setCollapsible(1, False)
        navigation.setMinimumWidth(px(self.MIN_WIDTH))
        settings = store()
        self.remembered_width = max(
            px(self.MIN_WIDTH),
            int_value(settings, key="ui/sidebarWidth", default=default_width),
        )
        self.preferred_open = (
            text_value(
                settings,
                key="ui/sidebarCollapsed",
                default="false",
            ).lower()
            != "true"
        )
        self._slide = QVariantAnimation(self)
        self._slide.setDuration(SIDEBAR_SLIDE_MS)
        self._slide.valueChanged.connect(self._resize_pane)
        self._slide.finished.connect(self._finish_layout)
        self.splitterMoved.connect(self._dragged)
        self.setSizes([0, 10_000])
        self.handle(1).setEnabled(False)

    def _resize_pane(self, width: int) -> None:
        """Allocate the remainder of the splitter to the workspace."""
        self.setSizes([width, sum(self.sizes()) - width])

    def _dragged(self) -> None:
        """Record a handle drag, including dragging the list closed."""
        self.stop_slide()
        width = self.sizes()[0]
        self.preferred_open = width > 0
        if self.preferred_open:
            self.remembered_width = width
        self._save()
        self.layout_changed.emit()

    def _save(self) -> None:
        """Persist the preferred width and visibility."""
        settings = store()
        settings.setValue("ui/sidebarWidth", self.remembered_width)
        settings.setValue(
            "ui/sidebarCollapsed",
            "false" if self.preferred_open else "true",
        )

    def _finish_layout(self) -> None:
        """Restore the drag minimum and publish the final geometry."""
        self._navigation.setMinimumWidth(px(self.MIN_WIDTH))
        self._resize_pane(self._slide.endValue())
        self.layout_changed.emit()

    def stop_slide(self) -> None:
        """Cancel motion and restore the minimum drag width."""
        self._slide.stop()
        self._navigation.setMinimumWidth(px(self.MIN_WIDTH))

    def finish_slide(self) -> None:
        """Finish pending motion when restoring a layout."""
        if self._slide.state() != QAbstractAnimation.State.Stopped:
            self._slide.setCurrentTime(self._slide.duration())

    def set_open(
        self,
        show: bool,
        *,
        user: bool = False,
        animate: bool = True,
    ) -> None:
        """Set visibility and remember an explicit user choice."""
        sliding = self._slide.state() != QAbstractAnimation.State.Stopped
        start = self.sizes()[0]
        self._slide.stop()
        if start > 0 and not sliding:
            self.remembered_width = start
        end = self.remembered_width if show else 0
        if user:
            self.preferred_open = show
        if user or start != end:
            self._save()
        if not animate or start == end:
            self._navigation.setMinimumWidth(px(self.MIN_WIDTH))
            self._resize_pane(end)
            self.layout_changed.emit()
            return
        self._navigation.setMinimumWidth(0)
        self._slide.setStartValue(start)
        self._slide.setEndValue(end)
        motion.play(self._slide)

    def toggle(self) -> None:
        """Reverse a pending slide or toggle the settled pane."""
        if self._slide.state() == QAbstractAnimation.State.Stopped:
            self.set_open(self.sizes()[0] == 0, user=True)
        else:
            self.set_open(self._slide.endValue() == 0, user=True)

    def show_workspace(self) -> None:
        """Enable dragging and restore the user's preferred layout."""
        self.handle(1).setEnabled(True)
        self.set_open(self.preferred_open)

    def show_tiles(self) -> None:
        """Give tiles the full width and disable dragging."""
        self.set_open(False, animate=False)
        self.handle(1).setEnabled(False)
