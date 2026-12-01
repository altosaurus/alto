"""Global MIDI input selector for the settings dialog."""

from PySide6.QtWidgets import QLabel

from alto.midi import MidiInput, input_sources
from alto.ui.widgets.dropdown import FieldComboBox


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
