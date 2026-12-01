"""Local plugin installation, removal, and restart prompts."""

from collections.abc import Callable
from html import escape
from os.path import samestat
from pathlib import Path

from PySide6.QtCore import QFile, QLockFile, QStandardPaths
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from alto.exercises.packs import InstalledPlugin, install_pack
from alto.location import database_path
from alto.ui.tools.plugins_dialog import PluginsDialog


def manage_plugins(
    parent: QWidget,
    *,
    restart: Callable[[], None],
    restart_after_removal: Callable[[], None],
) -> None:
    """Run the manager with local file commands and restart actions."""
    dialog = PluginsDialog(database_path().parent / "plugins", parent=parent)
    dialog.restart_requested.connect(restart)
    dialog.install_requested.connect(
        lambda: install_plugin(dialog, restart=restart),
    )
    dialog.uninstall_requested.connect(
        lambda plugin: uninstall_plugin(
            dialog,
            plugin=plugin,
            restart=restart_after_removal,
        ),
    )
    dialog.finished.connect(dialog.deleteLater)
    dialog.exec()


def install_plugin(
    parent: QWidget,
    *,
    restart: Callable[[], None],
) -> None:
    """Install the chosen ZIP and offer to restart with the new pack."""
    title = "Install plugin from file"
    name, _ = QFileDialog.getOpenFileName(
        parent,
        title,
        QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DownloadLocation,
        ),
        "Alto instrument packs (*.zip *.ZIP)",
    )
    if not name:
        return
    source = Path(name)
    try:
        pack_name = install_pack(
            source,
            folder=database_path().parent / "plugins",
        )
    except (ValueError, OSError) as error:
        QMessageBox.warning(parent, title, str(error))
        return
    message = (
        "<p>Installed "
        f"{escape(pack_name)}"
        ". Restart Alto now to use its exercises?</p>"
    )
    if (
        QMessageBox.question(parent, "Plugin installed", message)
        == QMessageBox.StandardButton.Yes
    ):
        restart()


def uninstall_plugin(
    parent: QWidget,
    *,
    plugin: InstalledPlugin,
    restart: Callable[[], None],
) -> None:
    """Confirm and trash the selected installation before restarting."""
    title = "Uninstall plugin"
    message = (
        "<p>Move <b>"
        f"{escape(plugin.title)}"
        "</b> ("
        f"{escape(plugin.path.name)}"
        ") to the system trash?</p>"
        "<p>Selecting a folder moves all its contents. Alto will "
        "restart. Your practice history is kept.</p>"
    )
    if (
        QMessageBox.question(parent, title, message)
        != QMessageBox.StandardButton.Yes
    ):
        return
    lock = QLockFile(str(plugin.path.parent / ".install.lock"))
    if not lock.tryLock(0):
        QMessageBox.warning(
            parent,
            title,
            "Another plugin change is in progress. Try again.",
        )
        return
    try:
        if not plugin.manifest.is_file() or not samestat(
            plugin.snapshot,
            plugin.path.lstat(),
        ):
            QMessageBox.warning(
                parent,
                title,
                (
                    "The installation changed. The list has been "
                    "refreshed; choose the plugin again."
                ),
            )
            return
        pack = QFile(str(plugin.path))
        if not pack.moveToTrash():
            QMessageBox.warning(
                parent,
                title,
                "Could not move "
                f"{plugin.path.name}"
                " to the system trash.\n\n"
                f"{pack.errorString()}",
            )
            return
    except OSError as error:
        QMessageBox.warning(parent, title, str(error))
        return
    finally:
        lock.unlock()
    restart()
