"""Application menu actions and popup placement."""

from importlib import metadata

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QKeySequence,
    QMoveEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QMessageBox,
    QToolButton,
    QWidget,
)

from alto import updates
from alto.report import bug_report_url, feature_request_url
from alto.ui.appearance import icons
from alto.ui.appearance.icons import (
    set_svg_icon,
    svg_icon,
)
from alto.ui.appearance.zoom import css


class _AdjacentSubmenu(QMenu):
    """
    Place the popup flush with the parent menu's outer edge.

    Examples
    --------
    >>> parent = QMenu()
    >>> submenu = _AdjacentSubmenu("Help", parent)
    >>> submenu.title()
    'Help'
    """

    def showEvent(self, event: QShowEvent) -> None:
        """
        Align the popup after it opens and after deferred platform
        placement.

        Parameters
        ----------
        event : QShowEvent
            The popup's show event.

        Examples
        --------
        >>> submenu = _AdjacentSubmenu("Help")
        >>> submenu.showEvent(QShowEvent())
        """
        super().showEvent(event)
        self._align_edge()
        # Qt/platform popup placement can run after showEvent returns.
        QTimer.singleShot(0, self, self._align_edge)

    def moveEvent(self, event: QMoveEvent) -> None:
        """
        Restore edge alignment if Qt moves an open submenu.

        Parameters
        ----------
        event : QMoveEvent
            The popup's move event.

        Examples
        --------
        >>> from PySide6.QtCore import QPoint
        >>> submenu = _AdjacentSubmenu("Help")
        >>> submenu.moveEvent(
        ...     QMoveEvent(QPoint(1, 1), QPoint())
        ... )
        """
        super().moveEvent(event)
        if self.isVisible():
            self._align_edge()

    def _align_edge(self) -> None:
        """
        Place a visible submenu beside its parent within the screen
        bounds.

        Examples
        --------
        >>> submenu = _AdjacentSubmenu("Help")
        >>> submenu._align_edge()  # hidden menus keep their position
        """
        if not self.isVisible():
            return
        parent = self.parentWidget()
        if not isinstance(parent, QMenu):
            return
        edge = parent.frameGeometry()
        x = edge.x() + edge.width()
        screen = parent.screen().availableGeometry()
        if x + self.width() > screen.x() + screen.width():
            x = edge.x() - self.width()
        offset = x - self.frameGeometry().x()
        if offset:
            self.move(self.x() + offset, self.y())


class AppMenuButton(QToolButton):
    """Display application commands and their keyboard shortcuts."""

    def __init__(self) -> None:
        """Build the main menu and its Tools and Help submenus."""
        super().__init__()
        self.setText("☰")
        self.setToolTip("Menu")
        self.setAccessibleName("Menu")
        self.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup,
        )
        self.setStyleSheet(
            css(
                (
                    "QToolButton { font-size: 16pt; } "
                    "QToolButton::menu-indicator { image: none; }"
                ),
            ),
        )
        menu = QMenu(self)
        tools_menu = _AdjacentSubmenu("Tools", menu)
        help_menu = _AdjacentSubmenu("Help", menu)
        # Transparent, frameless popups let the stylesheet's rounded
        # corners show.
        for popup in (menu, tools_menu, help_menu):
            popup.setObjectName("appMenu")
            popup.setWindowFlags(
                popup.windowFlags()
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.NoDropShadowWindowHint,
            )
            popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.profile_action = menu.addAction("")
        set_svg_icon(self.profile_action, icons.PROFILE, size=18)
        self.settings_action = menu.addAction("Settings…")
        set_svg_icon(self.settings_action, icons.GEAR, size=18)
        self.settings_action.setShortcut(QKeySequence("Ctrl+Alt+S"))
        menu.addSeparator()
        set_svg_icon(tools_menu, icons.TOOLS, size=18)
        menu.addMenu(tools_menu)
        self.import_action = tools_menu.addAction("Import backup…")
        set_svg_icon(self.import_action, icons.IMPORT, size=18)
        self.import_action.setToolTip(
            "Replace everything with a backup made earlier",
        )
        self.export_action = tools_menu.addAction("Export backup…")
        set_svg_icon(self.export_action, icons.EXPORT, size=18)
        self.export_action.setToolTip(
            (
                "Save everything Alto keeps (profiles, history and "
                "settings) to one file"
            ),
        )
        self.plugins_action = tools_menu.addAction("Plugins…")
        set_svg_icon(self.plugins_action, icons.PLUGIN, size=18)
        self.plugins_action.setToolTip(
            "Install, update, or uninstall instrument plugins",
        )
        self.exporter_action = tools_menu.addAction("Anki Exporter")

        icons.set_palette_icon(
            self.exporter_action,
            lambda palette: svg_icon(
                icons.FLASHCARDS,
                color=QColor(
                    "white"
                    if palette.window().color().lightness() < 128
                    else "black",
                ),
                size=18,
            ),
        )
        self.update_action = tools_menu.addAction("Check for updates…")
        set_svg_icon(self.update_action, icons.UPDATE, size=18)
        self.update_action.setToolTip(
            "See whether a newer Alto is available, and install it",
        )
        set_svg_icon(help_menu, icons.HELP, size=18)
        menu.addMenu(help_menu)
        documentation = help_menu.addAction("Documentation")
        set_svg_icon(documentation, icons.BOOK, size=18)
        documentation.triggered.connect(
            lambda: QDesktopServices.openUrl(
                QUrl("https://altosaurus.github.io/alto/getting-started/"),
            ),
        )
        report_issue = help_menu.addAction("Report an issue")
        set_svg_icon(report_issue, icons.ISSUE, size=18)
        report_issue.triggered.connect(
            lambda: QDesktopServices.openUrl(
                QUrl(bug_report_url()),
            ),
        )
        request_feature = help_menu.addAction("Request a feature")
        set_svg_icon(request_feature, icons.IDEA, size=18)
        request_feature.triggered.connect(
            lambda: QDesktopServices.openUrl(
                QUrl(feature_request_url()),
            ),
        )
        github = help_menu.addAction("GitHub")
        set_svg_icon(github, icons.GITHUB, size=18)
        github.triggered.connect(
            lambda: QDesktopServices.openUrl(
                QUrl("https://github.com/altosaurus/alto"),
            ),
        )
        self.about = help_menu.addAction("About")
        set_svg_icon(self.about, icons.INFO, size=18)
        menu.addSeparator()
        self.restart = menu.addAction("Restart")
        set_svg_icon(self.restart, icons.RESTART, size=18)
        self.restart.setShortcut(QKeySequence("Ctrl+R"))
        self.quit_action = menu.addAction("Quit")
        set_svg_icon(self.quit_action, icons.QUIT, size=18)
        self.quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        self.quit_action.triggered.connect(QApplication.quit)
        self.setMenu(menu)

    def set_profile(self, name: str | None) -> None:
        """Update the profile label and backup commands."""
        for action in (
            self.profile_action,
            self.export_action,
            self.import_action,
        ):
            action.setVisible(name is not None)
        if name is not None:
            self.profile_action.setText(f"Profile: {name}…")


def show_about(parent: QWidget) -> None:
    """Show the installed version and development status."""
    try:
        classifiers = metadata.metadata("alto").get_all("Classifier") or []
    except metadata.PackageNotFoundError:
        classifiers = []
    status = next(
        (
            item.rsplit(" - ", 1)[-1]
            for item in classifiers
            if item.startswith("Development Status :: ")
        ),
        "Unknown",
    )
    QMessageBox.about(
        parent,
        "About Alto",
        f"<h3>Alto {updates.installed_version()}</h3>"
        f"<p>Development status: {status}</p>"
        "<p>Learn and practice music theory with interactive exercises "
        "and lessons.</p>",
    )
