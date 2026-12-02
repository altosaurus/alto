"""
Choosing who is practicing. There is no password: a profile is just a
name that keeps its own history.

Examples
--------
>>> ProfileDialog(Database()).windowTitle()
'Welcome'
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from alto.learning import Database, Profile
from alto.ui.appearance.zoom import px


class ProfileDialog(QDialog):
    """
    Ask who is practicing: a first name on launch, then a list to switch
    between.

    On first launch (no profiles yet) it asks for a name. Afterwards it
    lists the profiles to switch between and lets you add
    another.

    Attributes
    ----------
    db : Database
        Where the profiles are kept.
    chosen : Profile or None
        The profile that was picked or created, once the dialog is
        accepted.
    profile_list : QListWidget
        The existing profiles.
    name_field : QLineEdit
        Where a new name is typed.
    error : QLabel
        Says why a name was refused.

    Examples
    --------
    >>> db = Database()
    >>> dialog = ProfileDialog(db)
    >>> dialog.windowTitle()  # nobody has a profile yet
    'Welcome'
    """

    def __init__(
        self,
        db: Database,
        *,
        current: Profile | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """
        Build the dialog for the profiles in a database.

        Parameters
        ----------
        db : Database
            The database whose profiles are listed and added to.
        current : Profile or None, default None
            The profile to select in the list at first. Keyword-only.
        parent : QWidget or None, default None
            The widget that owns the dialog. Keyword-only.

        Examples
        --------
        >>> database = Database()
        >>> _ = database.add_profile("Ada")
        >>> ProfileDialog(database).windowTitle()
        'Profile'
        """
        super().__init__(parent)
        self.db = db
        self.chosen: Profile | None = None
        profiles = db.profiles()
        self.setWindowTitle("Profile" if profiles else "Welcome")
        self.setModal(True)
        self.setMinimumWidth(px(380))
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        if profiles:
            lay.addWidget(QLabel("<h3>Switch profile</h3>"))
        else:
            lay.addWidget(QLabel("<h2>Welcome to Alto</h2>"))
            about = QLabel("Create a profile to keep track of your progress.")
            about.setWordWrap(True)
            about.setStyleSheet("color: gray;")
            lay.addWidget(about)

        self.profile_list = QListWidget(self)
        self.profile_list.setObjectName("panelList")
        self.profile_list.setVisible(bool(profiles))
        if profiles:
            self._populate_profiles(profiles, current=current)
            self.profile_list.itemDoubleClicked.connect(
                lambda _: self._use_selected(),
            )
            lay.addWidget(self.profile_list)
            lay.addWidget(QLabel("<b>New profile</b>"))

        row = QHBoxLayout()
        self.name_field = QLineEdit()
        self.name_field.setPlaceholderText("Your name")
        self.name_field.setMaxLength(40)
        self.name_field.returnPressed.connect(self._create)
        self.create_button = QPushButton(
            "Add" if profiles else "Create profile",
        )
        self.create_button.clicked.connect(self._create)
        row.addWidget(self.name_field, 1)
        row.addWidget(self.create_button)
        lay.addLayout(row)
        self.error = QLabel()
        self.error.setStyleSheet("color: #c62828;")
        self.error.setWordWrap(True)
        lay.addWidget(self.error)

        buttons = QDialogButtonBox()
        if profiles:
            use = buttons.addButton(
                "Use selected profile",
                QDialogButtonBox.ButtonRole.AcceptRole,
            )
            use.clicked.connect(self._use_selected)
        buttons.addButton(
            QDialogButtonBox.StandardButton.Cancel
            if profiles
            else QDialogButtonBox.StandardButton.Close,
        )
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        self.name_field.setFocus()

    def _populate_profiles(
        self,
        profiles: list[Profile],
        *,
        current: Profile | None,
    ) -> None:
        """
        Fill the chooser with profiles and select the initial row.

        Parameters
        ----------
        profiles : list of Profile
            Profiles in display order.
        current : Profile or None
            Active profile to highlight, if present.

        Examples
        --------
        Without an active profile, the first row is selected.
        """
        for profile in profiles:
            item = QListWidgetItem(profile.name)
            item.setData(Qt.ItemDataRole.UserRole, profile)
            self.profile_list.addItem(item)
            if current is not None and profile.id == current.id:
                self.profile_list.setCurrentItem(item)
        if self.profile_list.currentItem() is None:
            self.profile_list.setCurrentRow(0)

    def _create(self) -> None:
        """
        Create the profile named in the box and close, or say why it
        cannot be made.

        Examples
        --------
        >>> db = Database()
        >>> dialog = ProfileDialog(db)
        >>> dialog._create()  # no name typed
        >>> dialog.error.text()
        'Enter a name for the profile.'
        >>> dialog.name_field.setText("Ada")
        >>> dialog._create()
        >>> # noinspection PyUnresolvedReferences
        >>> dialog.chosen.name
        'Ada'
        """
        try:
            self.chosen = self.db.add_profile(self.name_field.text())
        except ValueError as e:
            self.error.setText(str(e))
            return
        self.accept()

    def _use_selected(self) -> None:
        """
        Choose the profile selected in the list and close.

        Examples
        --------
        >>> db = Database()
        >>> _ = db.add_profile("Ada")
        >>> dialog = ProfileDialog(db)
        >>> dialog._use_selected()
        >>> # noinspection PyUnresolvedReferences
        >>> dialog.chosen.name
        'Ada'
        """
        item = self.profile_list.currentItem()
        if item is not None:
            # Retrieve the profile from the row.
            self.chosen = item.data(Qt.ItemDataRole.UserRole)
            self.accept()


def prompt_for_profile(
    db: Database,
    *,
    current: Profile | None = None,
    parent: QWidget | None = None,
) -> Profile | None:
    """
    Open the picker and return the accepted profile.

    Parameters
    ----------
    db : Database
        Database providing the profile list and saving new profiles.
    current : Profile or None, default None
        Profile to preselect.
    parent : QWidget or None, default None
        Window that owns the picker.

    Returns
    -------
    Profile or None
        The chosen or newly created profile, or None on cancellation.

    Examples
    --------
    Confirming the active profile returns that profile.
    """
    dialog = ProfileDialog(
        db=db,
        current=current,
        parent=parent,
    )
    if dialog.exec() == QDialog.DialogCode.Accepted:
        return dialog.chosen
    return None
