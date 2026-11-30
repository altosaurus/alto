"""ALSA keyboard input for answering a question with a played pitch."""

from __future__ import annotations

import re
import subprocess

from PySide6.QtCore import (
    QObject,
    QProcess,
    Signal,
)
from PySide6.QtWidgets import QLabel

from alto.ui.store import (
    store,
    text_value,
)
from alto.ui.widgets.dropdown import FieldComboBox

_PORT = re.compile(r"\s*(\d+:\d+)\s+(.+)")
_NOTE_ON = re.compile(
    rb"\s*\d+:\d+\s+Note on\s+\d+, note (\d+), velocity (\d+)\s*",
)


def input_sources() -> tuple[dict[str, str], str]:
    """
    List the available ALSA keyboard outputs.

    Returns
    -------
    tuple of dict and str
        Display names mapped to port addresses, and a discovery message.
    """
    try:
        result = subprocess.run(
            ["aseqdump", "-l"],
            capture_output=True,
            timeout=1,
            check=True,
        )
    except FileNotFoundError:
        return {}, "Install alsa-utils to enable MIDI."
    except (OSError, subprocess.SubprocessError):
        return {}, "Could not list ALSA MIDI inputs."
    sources = {}
    for line in result.stdout.decode(errors="replace").splitlines():
        match = _PORT.fullmatch(line)
        if match is not None and not match[1].startswith("0:"):
            port, name = match.groups()
            sources[f"{' '.join(name.split())} ({port})"] = port
    return sources, "" if sources else "No MIDI inputs found."


class MidiInput(QObject):
    """Own the shared ALSA keyboard subscription."""

    note_pressed = Signal(int)
    status_changed = Signal(str)

    def __init__(self, parent: QObject) -> None:
        """Restore the saved keyboard when it is available."""
        super().__init__(parent)
        self.source = ""
        self.message = ""
        self._port = ""
        self._process = QProcess(self)
        self._process.readyReadStandardOutput.connect(self._read)
        self._process.errorOccurred.connect(self._ended)
        self._process.finished.connect(self._ended)
        self.restore()

    def restore(self) -> None:
        """Apply the saved input at startup or after settings change."""
        source = text_value(store(), key="midi/source", default="")
        self.disconnect_port()
        self.source = source
        if not source:
            self._set_message("")
            return
        sources, message = input_sources()
        if source in sources:
            self._listen(sources[source])
            return
        # ALSA can renumber a client after a reboot.
        name = source.rpartition(" (")[0]
        matches = [key for key in sources if key.rpartition(" (")[0] == name]
        if len(matches) == 1:
            self.select(matches[0], port=sources[matches[0]])
        else:
            self._set_message(message or "Saved MIDI input unavailable.")

    def select(self, source: str, *, port: str) -> None:
        """Save the selected source and apply it immediately."""
        self.disconnect_port()
        self.source = source
        store().setValue("midi/source", source)
        self._set_message("")
        if port:
            self._listen(port)

    def _listen(self, port: str) -> None:
        """Subscribe to the selected ALSA address."""
        self._port = port
        self._set_message(f"Listening to MIDI input {port}.")
        self._process.start("aseqdump", ["-p", port])

    def _set_message(self, message: str) -> None:
        """Show the current connection status in any open selector."""
        self.message = message
        self.status_changed.emit(message)

    def _read(self) -> None:
        """
        Deliver complete note-on messages and handle removal of the
        selected source.
        """
        while self._port and self._process.canReadLine():
            line = self._process.readLine().data()
            if b"Port unsubscribed" in line:
                self.disconnect_port()
                self._set_message(
                    "Keyboard disconnected. Choose an input to reconnect.",
                )
                return
            match = _NOTE_ON.fullmatch(line)
            if match and int(match[2]) > 0 and 0 <= int(match[1]) <= 127:
                self.note_pressed.emit(int(match[1]))

    def _ended(self) -> None:
        """
        Report an interrupted connection in the settings dialog.
        """
        if self._port:
            self._port = ""
            self._set_message(
                "MIDI input unavailable. Choose an input to reconnect.",
            )

    def disconnect_port(self) -> None:
        """Stop listening and keep the saved source."""
        self._port = ""
        if self._process.state() != QProcess.ProcessState.NotRunning:
            self._process.kill()
            self._process.waitForFinished(1000)
        if self._process.isOpen():
            self._process.readAllStandardOutput()


class MidiSourcePicker(FieldComboBox):
    """Select the keyboard used throughout the application."""

    def __init__(self, midi: MidiInput, *, status: QLabel) -> None:
        """Show the saved source even when its keyboard is unplugged."""
        super().__init__()
        self.midi = midi
        self.status = status
        self.setAccessibleName("MIDI input")
        self.activated.connect(self._select)
        self.midi.status_changed.connect(self._show_source)
        self._refresh()

    def _refresh(self) -> None:
        """List current ports and display the saved choice."""
        sources, message = input_sources()
        self.clear()
        self.addItem("Off", "")
        for name, port in sources.items():
            self.addItem(name, port)
        self._show_source(message or self.midi.message)

    def _show_source(self, message: str) -> None:
        """Show the selected source and its status."""
        source = self.midi.source
        if source and self.findText(source) < 0:
            self.addItem(source, None)
        self.setCurrentIndex(self.findText(source) if source else 0)
        self.status.setText(message)

    def showPopup(self) -> None:
        """Refresh the available sources before opening the menu."""
        self._refresh()
        super().showPopup()

    def _select(self, index: int) -> None:
        """Apply an available keyboard or switch MIDI input off."""
        port = self.itemData(index)
        if isinstance(port, str):
            self.midi.select(self.itemText(index) if port else "", port=port)
