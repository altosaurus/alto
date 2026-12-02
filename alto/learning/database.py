"""
The SQLite store: profiles, every answer given, and what is known about
each question. Pure Python (no Qt).

Examples
--------
>>> db = Database()
>>> ada = db.add_profile("Ada")
>>> db.add_attempt(
...     ada.id,
...     exercise="NoteNames",
...     item_key="k",
...     attempt_no=1,
...     answer="C",
...     correct=True,
...     duration_ms=2000,
...     answered_at=100.0,
... )
>>> db.count_attempts(ada.id)
1
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import (
    KW_ONLY,
    dataclass,
)
from pathlib import Path

SCHEMA_VERSION = 7

_ANSWER_COLUMNS = (
    "a.answered_at, a.exercise, a.item_key, a.answer, "
    "a.correct, a.attempt_no, a.duration_ms, i.payload, s.due"
)
_ANSWER_JOINS = (
    "JOIN profiles p ON p.id = a.profile_id "
    "LEFT JOIN items i ON (i.profile_id, i.exercise, i.item_key) = "
    "(a.profile_id, a.exercise, a.item_key) "
    "LEFT JOIN review_schedules s ON (s.profile_id, s.exercise, "
    "s.item_key, s.scheduler) "
    "= (a.profile_id, a.exercise, a.item_key, p.scheduler)"
)

_SCHEMA = """
CREATE TABLE profiles (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    created_at  REAL NOT NULL
);

-- One row per answer given, including wrong ones: a question answered on the
-- third try has three rows.
CREATE TABLE attempts (
    id          INTEGER PRIMARY KEY,
    profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    exercise    TEXT NOT NULL,
    item_key    TEXT NOT NULL,
    -- 1 for the first answer to this showing of the question
    attempt_no  INTEGER NOT NULL,
    answer      TEXT NOT NULL,
    correct     INTEGER NOT NULL,
    -- from the question appearing (first attempt) or the previous attempt
    -- (later ones)
    duration_ms INTEGER NOT NULL,
    answered_at REAL NOT NULL
);
CREATE INDEX attempts_by_item ON attempts(profile_id, exercise, item_key);

-- What the learner's history says about one question. `strain` is how much
-- practice it needs (higher is more).
CREATE TABLE items (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    exercise         TEXT NOT NULL,
    item_key         TEXT NOT NULL,
    strain           REAL NOT NULL,
    -- times the question was shown and answered
    seen             INTEGER NOT NULL DEFAULT 0,
    first_try_right  INTEGER NOT NULL DEFAULT 0,
    wrong_attempts   INTEGER NOT NULL DEFAULT 0,
    -- time to the first answer, summed over showings
    total_first_ms   INTEGER NOT NULL DEFAULT 0,
    last_seen        REAL NOT NULL,
    -- the exercise settings it was asked under
    signature        TEXT NOT NULL,
    -- the question itself, so it can be asked again
    payload          TEXT NOT NULL,
    PRIMARY KEY (profile_id, exercise, item_key)
);
"""


_CALENDAR_SCHEMA = """
ALTER TABLE profiles ADD COLUMN scheduler TEXT NOT NULL DEFAULT 'Alto';
CREATE TABLE practice_cards (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    exercise TEXT NOT NULL,
    item_key TEXT NOT NULL,
    signature TEXT NOT NULL,
    payload TEXT NOT NULL,
    introduced_on TEXT,
    PRIMARY KEY (profile_id, exercise, item_key)
);
CREATE TABLE review_schedules (
    profile_id INTEGER NOT NULL,
    exercise TEXT NOT NULL,
    item_key TEXT NOT NULL,
    scheduler TEXT NOT NULL,
    due REAL NOT NULL,
    state TEXT NOT NULL,
    PRIMARY KEY (profile_id, exercise, item_key, scheduler),
    FOREIGN KEY (profile_id, exercise, item_key) REFERENCES practice_cards ON
        DELETE CASCADE
);
INSERT INTO practice_cards (profile_id, exercise, item_key, signature, payload)
SELECT profile_id, exercise, item_key, signature, payload FROM items;
CREATE TRIGGER remember_practiced_card AFTER INSERT ON items BEGIN
    INSERT OR IGNORE INTO practice_cards (profile_id, exercise, item_key,
        signature, payload)
    VALUES (NEW.profile_id, NEW.exercise, NEW.item_key, NEW.signature,
        NEW.payload);
END;
"""


_LIMITS_SCHEMA = """
CREATE TABLE practice_limits (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    exercise TEXT NOT NULL,
    new_cards INTEGER CHECK (new_cards >= 0),
    reviews INTEGER CHECK (reviews >= 0),
    PRIMARY KEY (profile_id, exercise)
);
CREATE TABLE daily_reviews (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    exercise TEXT NOT NULL,
    day TEXT NOT NULL,
    completed INTEGER NOT NULL,
    PRIMARY KEY (profile_id, exercise, day)
);
ALTER TABLE practice_cards ADD COLUMN pending_new INTEGER NOT NULL DEFAULT 0;
UPDATE practice_cards AS c SET pending_new = 1 WHERE introduced_on IS NOT NULL
    AND NOT EXISTS (SELECT 1 FROM items i WHERE (i.profile_id, i.exercise,
        i.item_key) = (c.profile_id, c.exercise, c.item_key))
    AND NOT EXISTS (SELECT 1 FROM review_schedules s
                    WHERE (s.profile_id, s.exercise, s.item_key) =
                        (c.profile_id, c.exercise, c.item_key));
"""


_UNLIMITED_LIMITS_SCHEMA = """
ALTER TABLE practice_limits RENAME TO practice_limits_v3;
CREATE TABLE practice_limits (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    exercise TEXT NOT NULL,
    new_cards INTEGER CHECK (new_cards >= -1),
    reviews INTEGER CHECK (reviews >= -1),
    PRIMARY KEY (profile_id, exercise)
);
INSERT INTO practice_limits (profile_id, exercise, new_cards, reviews)
SELECT profile_id, exercise, new_cards, reviews FROM practice_limits_v3;
DROP TABLE practice_limits_v3;
"""


_GRADING_SCHEMA = """
ALTER TABLE profiles ADD COLUMN self_grading INTEGER NOT NULL DEFAULT 0;
ALTER TABLE review_schedules ADD COLUMN last_rating INTEGER NOT NULL DEFAULT 3;
UPDATE review_schedules SET last_rating = CASE
    WHEN (scheduler = 'FSRS' AND json_extract(state, '$.step') = 0)
      OR (scheduler = 'SM-2' AND json_extract(state, '$[1]') = 0) THEN 1
    ELSE 3 END;
"""


_ISOLATE_CALENDAR_SCHEMA = """
DROP TRIGGER remember_practiced_card;
-- Old adaptive-only cards have no calendar introduction or grade. Their
-- history remains in items and attempts.
DELETE FROM practice_cards AS c WHERE introduced_on IS NULL AND NOT EXISTS (
    SELECT 1 FROM review_schedules s WHERE (s.profile_id, s.exercise,
        s.item_key)=(c.profile_id, c.exercise, c.item_key)
);
-- An adaptive answer could mark a calendar introduction complete without
-- grading it.
UPDATE practice_cards AS c SET pending_new=1 WHERE introduced_on IS NOT NULL
    AND pending_new=0 AND NOT EXISTS (
    SELECT 1 FROM review_schedules s WHERE (s.profile_id, s.exercise,
        s.item_key)=(c.profile_id, c.exercise, c.item_key)
);
"""


_RESPONSE_TIME_SCHEMA = """
ALTER TABLE profiles ADD COLUMN easy_percent INTEGER NOT NULL DEFAULT 15
    CHECK(easy_percent BETWEEN 0 AND 100);
ALTER TABLE profiles ADD COLUMN hard_percent INTEGER NOT NULL DEFAULT 15
    CHECK(hard_percent BETWEEN 0 AND 100);
ALTER TABLE attempts ADD COLUMN timing_valid INTEGER NOT NULL DEFAULT 1;
CREATE INDEX attempts_by_speed_sample ON attempts(profile_id, exercise,
    answered_at DESC, id DESC)
WHERE attempt_no = 1 AND correct = 1 AND duration_ms > 0 AND timing_valid = 1;
"""


def check_snapshot(data: bytes) -> tuple[int, int, int]:
    """
    Check that bytes are an intact Alto database that this version can
    read, and say what is in it.

    Parameters
    ----------
    data : bytes
        A snapshot, as `Database.snapshot` returns it.

    Returns
    -------
    tuple of (int, int, int)
        The schema version, the number of profiles and the number of
        answers.

    Raises
    ------
    ValueError
        If the data is not a SQLite database, is damaged, is not an Alto
        database, or has a newer schema than this version knows.

    Examples
    --------
    >>> check_snapshot(Database().snapshot()) == (
    ...     SCHEMA_VERSION,
    ...     0,
    ...     0,
    ... )
    True
    >>> check_snapshot(b"not a database")
    Traceback (most recent call last):
        ...
    ValueError: This is not an Alto database.
    """
    copy = sqlite3.connect(":memory:")
    try:
        try:
            copy.deserialize(data)
            version = copy.execute("PRAGMA user_version").fetchone()[0]
            intact = (
                copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            )
            tables = {
                r[0]
                for r in copy.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'",
                )
            }
        except sqlite3.DatabaseError:
            raise ValueError("This is not an Alto database.") from None
        if not intact:
            raise ValueError("The database in this file is damaged.")
        if not {"profiles", "attempts", "items"} <= tables or version < 1:
            raise ValueError("This is not an Alto database.")
        if version > SCHEMA_VERSION:
            raise ValueError(
                (
                    "This was made by a newer version of Alto. Update Alto"
                    " to read it."
                ),
            )
        if (
            version >= 2
            and not {"practice_cards", "review_schedules"} <= tables
        ):
            raise ValueError(
                "The practice schedule is missing from this database.",
            )
        if version >= 3 and not {"practice_limits", "daily_reviews"} <= tables:
            raise ValueError(
                "The daily practice limits are missing from this database.",
            )
        profiles = copy.execute("SELECT COUNT(*) FROM profiles").fetchone()[0]
        attempts = copy.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
        return version, profiles, attempts
    finally:
        copy.close()


@dataclass(frozen=True)
class Profile:
    """
    A person who practices: their answers are kept apart from everyone
    else's.

    Attributes
    ----------
    id : int
        The profile's row number in the database.
    name : str
        The name shown in the interface. Keyword-only.

    Examples
    --------
    >>> Profile(1, name="Ada")
    Profile(id=1, name='Ada')
    """

    id: int
    _: KW_ONLY
    name: str


@dataclass(frozen=True)
class ItemRecord:
    """
    What a profile's history says about one question.

    Attributes
    ----------
    strain : float
        How much practice the question needs; higher means it comes back
        sooner.
    seen : int
        How many times the question was shown and answered.
        Keyword-only.
    first_try_right : int
        How many of those showings were answered right on the first try.
        Keyword-only.
    wrong_attempts : int
        How many wrong answers there have been in all. Keyword-only.
    total_first_ms : int
        Time to the first answer, summed over the showings, in
        milliseconds. Keyword-only.
    last_seen : float
        When the question was last answered, as a timestamp.
        Keyword-only.
    signature : str
        The exercise settings it was asked under; it is only asked again
        while these are unchanged. Keyword-only.
    payload : str
        The question itself as JSON, so it can be asked again.
        Keyword-only.
    item_key : str, default ""
        The question's identity. Empty when the record is built to be
        saved, filled in when it is read back. Keyword-only.

    Examples
    --------
    >>> record = ItemRecord(
    ...     2.0,
    ...     seen=3,
    ...     first_try_right=1,
    ...     wrong_attempts=2,
    ...     total_first_ms=9000,
    ...     last_seen=100.0,
    ...     signature="s",
    ...     payload="{}",
    ... )
    >>> record.seen
    3
    """

    strain: float
    _: KW_ONLY
    seen: int
    first_try_right: int
    wrong_attempts: int
    total_first_ms: int
    last_seen: float
    signature: str
    payload: str
    item_key: str = ""


class Database:
    """
    The SQLite database behind profiles, answers and per-question
    history.

    Attributes
    ----------
    conn : sqlite3.Connection
        The open connection, with rows returned as `sqlite3.Row` so
        columns can be read by name.

    Examples
    --------
    >>> db = Database()  # in memory; give a path to keep it on disk
    >>> db.profiles()
    []
    >>> db.add_profile("Ada")
    Profile(id=1, name='Ada')
    """

    def __init__(self, path: str | Path = ":memory:") -> None:
        """
        Open the database, creating it and its tables if they do not
        exist.

        Parameters
        ----------
        path : str or Path, default ":memory:"
            The file to use, whose folder is created if needed, or
            ":memory:" for a throwaway database.

        Examples
        --------
        >>> db = Database()
        >>> db.conn.execute(
        ...     "PRAGMA user_version"
        ... ).fetchone()[0] == SCHEMA_VERSION
        True
        """
        self.path = str(path)
        if self.path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._migrate()

    def _migrate(self) -> None:
        """
        Create the tables or migrate an existing database to the current
        schema.

        Examples
        --------
        >>> db = Database()
        >>> db._migrate()  # already up to date: nothing happens
        >>> sorted(
        ...     r["name"]
        ...     for r in db.conn.execute(
        ...         "SELECT name FROM sqlite_master WHERE type = "
        ...         "'table'"
        ...     )
        ... )
        ['attempts', 'daily_reviews', 'items', 'practice_cards',
        'practice_limits', 'profiles', 'review_schedules']
        """
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if version < SCHEMA_VERSION:
            schema = "".join(
                (
                    _SCHEMA,
                    _CALENDAR_SCHEMA,
                    _LIMITS_SCHEMA,
                    _UNLIMITED_LIMITS_SCHEMA,
                    _GRADING_SCHEMA,
                    _ISOLATE_CALENDAR_SCHEMA,
                    _RESPONSE_TIME_SCHEMA,
                )[version:],
            )
            with self.conn:
                self.conn.executescript(
                    "BEGIN;\n"
                    f"{schema}"
                    "\nPRAGMA user_version = "
                    f"{SCHEMA_VERSION}"
                    "; COMMIT;",
                )
        # An index changes no data, so it is made here rather than in a
        # new version of the schema: an older Alto can still
        # open the file, and ignores it. It serves "this profile's
        # answers since a date", which the statistics ask for.
        with self.conn:
            self.conn.execute(
                (
                    "CREATE INDEX IF NOT EXISTS attempts_by_time ON "
                    "attempts(profile_id, answered_at)"
                ),
            )

    @contextmanager
    def write_transaction(self) -> Iterator[None]:
        """
        Share the caller's write transaction or begin one before reading
        the state to be updated.

        Yields
        ------
        None
            Control while the transaction is active.

        Examples
        --------
        >>> db = Database()
        >>> with db.write_transaction():
        ...     print(db.conn.in_transaction)
        True
        >>> db.conn.in_transaction
        False
        """
        if self.conn.in_transaction:
            yield
        else:
            with self.conn:
                self.conn.execute("BEGIN IMMEDIATE")
                yield

    def close(self) -> None:
        """
        Close the connection.

        Examples
        --------
        >>> db = Database()
        >>> db.close()
        """
        self.conn.close()

    def snapshot(self) -> bytes:
        """
        Return the whole database as bytes: every profile, answer and
        question record, exactly as they are now.

        Returns
        -------
        bytes
            A complete SQLite database, which `restore` can load into
            another database.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> check_snapshot(db.snapshot()) == (
        ...     SCHEMA_VERSION,
        ...     1,
        ...     0,
        ... )
        True
        """
        self.conn.commit()
        return self.conn.serialize()

    def restore(self, data: bytes) -> None:
        """
        Replace everything in the database with a snapshot, so it is
        exactly as it was when the snapshot was taken.

        Profiles, answers and question records that are here now are
        gone afterwards, and the ones in the snapshot take their
        place with the same ids. A snapshot made by an older version of
        Alto is brought up to date.

        Parameters
        ----------
        data : bytes
            A snapshot, as `snapshot` returns it.

        Raises
        ------
        ValueError
            If the data is not an intact Alto database, or was made by a
            newer version of Alto. The database is not changed.

        Examples
        --------
        >>> source = Database()
        >>> ada = source.add_profile("Ada")
        >>> target = Database()
        >>> _ = target.add_profile("Someone else")
        >>> target.restore(source.snapshot())
        >>> [p.name for p in target.profiles()]
        ['Ada']
        """
        check_snapshot(
            data,
        )  # nothing is touched unless the whole snapshot is sound
        copy = Database()
        try:
            copy.conn.deserialize(data)
            try:
                copy._migrate()
            except sqlite3.DatabaseError as error:
                raise ValueError(
                    "The backup’s practice history could not be migrated.",
                ) from error
            copy.conn.backup(self.conn)
        finally:
            copy.close()

    # -- profiles
    # ------------------------------------------------------------------

    def profiles(self) -> list[Profile]:
        """
        Return every profile, sorted by name without regard to case.

        Returns
        -------
        list of Profile
            The profiles.

        Examples
        --------
        >>> db = Database()
        >>> _ = db.add_profile("ben")
        >>> _ = db.add_profile("Ada")
        >>> [p.name for p in db.profiles()]
        ['Ada', 'ben']
        """
        rows = self.conn.execute(
            "SELECT id, name FROM profiles ORDER BY name COLLATE NOCASE",
        ).fetchall()
        return [Profile(r["id"], name=r["name"]) for r in rows]

    def profile(self, profile_id: int) -> Profile | None:
        """
        Return one profile by its id.

        Parameters
        ----------
        profile_id : int
            The profile's id.

        Returns
        -------
        Profile or None
            The profile, or None if there is none with that id.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> # noinspection PyUnresolvedReferences
        >>> db.profile(ada.id).name
        'Ada'
        >>> db.profile(999) is None
        True
        """
        r = self.conn.execute(
            "SELECT id, name FROM profiles WHERE id = ?",
            (profile_id,),
        ).fetchone()
        return Profile(r["id"], name=r["name"]) if r else None

    def add_profile(
        self,
        name: str,
    ) -> Profile:
        """
        Create a profile.

        Parameters
        ----------
        name : str
            The name. Runs of spaces are collapsed to one, and case does
            not matter when checking for a duplicate.

        Returns
        -------
        Profile
            The new profile.

        Raises
        ------
        ValueError
            If the name is empty, or is already taken.

        Examples
        --------
        >>> db = Database()
        >>> db.add_profile("  Ada   Lovelace ")
        Profile(id=1, name='Ada Lovelace')
        >>> db.add_profile("ada lovelace")
        Traceback (most recent call last):
            ...
        ValueError: There is already a profile called ada lovelace.
        """
        name = " ".join(name.split())
        if not name:
            raise ValueError("Enter a name for the profile.")
        try:
            with self.conn:
                cur = self.conn.execute(
                    "INSERT INTO profiles (name, created_at) VALUES (?, ?)",
                    (name, time.time()),
                )
        except sqlite3.IntegrityError:
            raise ValueError(
                f"There is already a profile called {name}.",
            ) from None
        row_id = cur.lastrowid
        assert row_id is not None  # an INSERT always gives the new row an id
        return Profile(row_id, name=name)

    def delete_profile(self, profile_id: int) -> None:
        """
        Delete a profile together with all of its answers and question
        history.

        Parameters
        ----------
        profile_id : int
            The profile's id.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> db.delete_profile(ada.id)
        >>> db.profiles()
        []
        """
        with self.conn:
            self.conn.execute(
                "DELETE FROM profiles WHERE id = ?",
                (profile_id,),
            )

    # -- answers and what they say about each question
    # -----------------------------------------------------------

    def get_item(
        self,
        profile_id: int,
        *,
        exercise: str,
        item_key: str,
    ) -> ItemRecord | None:
        """
        Return what is known about one question for a profile.

        Parameters
        ----------
        profile_id : int
            The profile's id.
        exercise : str
            The exercise's class name. Keyword-only.
        item_key : str
            The question's identity. Keyword-only.

        Returns
        -------
        ItemRecord or None
            The record, or None if the question has never been answered.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> db.get_item(
        ...     ada.id,
        ...     exercise="NoteNames",
        ...     item_key="k",
        ... ) is None
        True
        """
        r = self.conn.execute(
            (
                "SELECT * FROM items WHERE profile_id = ? AND exercise = ?"
                " AND item_key = ?"
            ),
            (profile_id, exercise, item_key),
        ).fetchone()
        return self._item(r) if r else None

    def save_item(
        self,
        profile_id: int,
        *,
        exercise: str,
        item_key: str,
        item: ItemRecord,
    ) -> None:
        """
        Store what is known about a question, replacing any earlier
        record of it.

        Parameters
        ----------
        profile_id : int
            The profile's id.
        exercise : str
            The exercise's class name. Keyword-only.
        item_key : str
            The question's identity. Keyword-only.
        item : ItemRecord
            What to store. Keyword-only.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> record = ItemRecord(
        ...     2.0,
        ...     seen=1,
        ...     first_try_right=0,
        ...     wrong_attempts=1,
        ...     total_first_ms=3000,
        ...     last_seen=100.0,
        ...     signature="s",
        ...     payload="{}",
        ... )
        >>> db.save_item(
        ...     ada.id,
        ...     exercise="NoteNames",
        ...     item_key="k",
        ...     item=record,
        ... )
        >>> # noinspection PyUnresolvedReferences
        >>> db.get_item(
        ...     ada.id,
        ...     exercise="NoteNames",
        ...     item_key="k",
        ... ).strain
        2.0
        """
        with self.write_transaction():
            self.conn.execute(
                "INSERT INTO items (profile_id, exercise, item_key, strain,"
                " seen, first_try_right, wrong_attempts, "
                "total_first_ms, last_seen, signature, payload) VALUES (?, "
                "?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (profile_id, exercise, item_key) DO UPDATE SET"
                " strain = excluded.strain, "
                "seen = excluded.seen, first_try_right = "
                "excluded.first_try_right, "
                "wrong_attempts = excluded.wrong_attempts, total_first_ms ="
                " excluded.total_first_ms, "
                "last_seen = excluded.last_seen, signature = "
                "excluded.signature, payload = excluded.payload",
                (
                    profile_id,
                    exercise,
                    item_key,
                    item.strain,
                    item.seen,
                    item.first_try_right,
                    item.wrong_attempts,
                    item.total_first_ms,
                    item.last_seen,
                    item.signature,
                    item.payload,
                ),
            )

    def add_attempt(
        self,
        profile_id: int,
        *,
        exercise: str,
        item_key: str,
        attempt_no: int,
        answer: str,
        correct: bool,
        duration_ms: int,
        answered_at: float,
        timing_valid: bool = True,
    ) -> None:
        """
        Log one answer, right or wrong.

        Parameters
        ----------
        profile_id : int
            The profile's id.
        exercise : str
            The exercise's class name. Keyword-only.
        item_key : str
            The question's identity. Keyword-only.
        attempt_no : int
            1 for the first answer to this showing of the question, 2
            for the second and so on. Keyword-only.
        answer : str
            What was answered. Keyword-only.
        correct : bool
            Whether it was right. Keyword-only.
        duration_ms : int
            How long it took, in milliseconds. Keyword-only.
        answered_at : float
            When it was answered, as a timestamp. Keyword-only.

        timing_valid : bool
            Whether the question remained available for an uninterrupted
            response.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> db.add_attempt(
        ...     ada.id,
        ...     exercise="NoteNames",
        ...     item_key="k",
        ...     attempt_no=1,
        ...     answer="C",
        ...     correct=False,
        ...     duration_ms=1500,
        ...     answered_at=50.0,
        ... )
        >>> [
        ...     (r["answer"], r["correct"])
        ...     for r in db.attempts(ada.id)
        ... ]
        [('C', 0)]
        """
        with self.write_transaction():
            self.conn.execute(
                "INSERT INTO attempts (profile_id, exercise, item_key, "
                "attempt_no, answer, correct, duration_ms, "
                "answered_at, timing_valid) VALUES (?, ?, ?, ?, ?, ?, ?, ?,"
                " ?)",
                (
                    profile_id,
                    exercise,
                    item_key,
                    attempt_no,
                    answer,
                    int(correct),
                    duration_ms,
                    answered_at,
                    timing_valid,
                ),
            )

    def attempts(
        self,
        profile_id: int,
        *,
        exercise: str | None = None,
    ) -> list[sqlite3.Row]:
        """
        Return all of a profile's answers in the order they were given.

        Parameters
        ----------
        profile_id : int
            The profile's id.
        exercise : str or None, default None
            Only answers to this exercise (its class name); every
            exercise if None. Keyword-only.

        Returns
        -------
        list of sqlite3.Row
            Every column of each answer.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> for i, name in enumerate(
        ...     ["NoteNames", "IntervalNames"]
        ... ):
        ...     db.add_attempt(
        ...         ada.id,
        ...         exercise=name,
        ...         item_key="k",
        ...         attempt_no=1,
        ...         answer="x",
        ...         correct=True,
        ...         duration_ms=1000,
        ...         answered_at=float(i),
        ...     )
        >>> [r["exercise"] for r in db.attempts(ada.id)]
        ['NoteNames', 'IntervalNames']
        >>> [
        ...     r["exercise"]
        ...     for r in db.attempts(
        ...         ada.id, exercise="IntervalNames"
        ...     )
        ... ]
        ['IntervalNames']
        """
        sql, args = "SELECT * FROM attempts WHERE profile_id = ?", [profile_id]
        if exercise:
            sql, args = sql + " AND exercise = ?", args + [exercise]
        return self.conn.execute(sql + " ORDER BY id", args).fetchall()

    @staticmethod
    def _scope(
        profile_ids: list[int] | None,
        *,
        exercise: str | None,
        time_column: str,
        since: float | None,
    ) -> tuple[str, list]:
        """
        Return the WHERE clause shared by the statistics queries: which
        profiles, which exercise, and from when.

        Parameters
        ----------
        profile_ids : list of int or None
            The profiles to include; every profile if None.
        exercise : str or None
            Only this exercise (its class name); every exercise if None.
            Keyword-only.
        time_column : str
            The column that `since` is compared with. Keyword-only.
        since : float or None
            Only rows from this timestamp on; the whole history if None.
            Keyword-only.

        Returns
        -------
        tuple of (str, list)
            The SQL condition, with `?` placeholders, and the values for
            them.

        Examples
        --------
        >>> Database._scope(
        ...     [1, 2],
        ...     exercise="NoteNames",
        ...     time_column="answered_at",
        ...     since=10.0,
        ... )
        ('1 = 1 AND profile_id IN (?,?) AND exercise = ? AND answered_at
        >= ?', [1, 2, 'NoteNames', 10.0])
        >>> Database._scope(
        ...     None,
        ...     exercise=None,
        ...     time_column="answered_at",
        ...     since=None,
        ... )
        ('1 = 1', [])
        """
        clauses, args = ["1 = 1"], []
        if profile_ids is not None:
            clauses.append(
                "profile_id IN ("
                f"{','.join('?' * len(profile_ids)) or 'NULL'}"
                ")",
            )
            args += list(profile_ids)
        if exercise:
            clauses.append("exercise = ?")
            args.append(exercise)
        if since is not None:
            clauses.append(f"{time_column} >= ?")
            args.append(since)
        return " AND ".join(clauses), args

    def attempts_in(
        self,
        profile_ids: list[int] | None = None,
        *,
        exercise: str | None = None,
        since: float | None = None,
        item_key: str | None = None,
    ) -> list[sqlite3.Row]:
        """
        Return answers given, oldest first, for some profiles, an
        exercise and a period.

        Parameters
        ----------
        profile_ids : list of int or None, default None
            The profiles to include; every profile if None.
        exercise : str or None, default None
            Only this exercise (its class name); every exercise if None.
            Keyword-only.
        since : float or None, default None
            Only answers from this timestamp on; the whole history if
            None. Keyword-only.
        item_key : str or None, default None
            Only answers for this question key. Pass the exercise to
            identify the question. Keyword-only.

        Returns
        -------
        list of sqlite3.Row
            Each answer's exercise, attempt number, correctness,
            duration in milliseconds and time.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> for t in (10.0, 20.0, 30.0):
        ...     db.add_attempt(
        ...         ada.id,
        ...         exercise="NoteNames",
        ...         item_key="k",
        ...         attempt_no=1,
        ...         answer="C",
        ...         correct=True,
        ...         duration_ms=1000,
        ...         answered_at=t,
        ...     )
        >>> [
        ...     r["answered_at"]
        ...     for r in db.attempts_in(
        ...         [ada.id], since=15.0
        ...     )
        ... ]
        [20.0, 30.0]
        """
        where, args = self._scope(
            profile_ids,
            exercise=exercise,
            time_column="answered_at",
            since=since,
        )
        if item_key is not None:
            where += " AND item_key = ?"
            args.append(item_key)
        return self.conn.execute(
            "SELECT exercise, attempt_no, correct, duration_ms, answered_at"
            " FROM attempts "
            f"WHERE {where} ORDER BY answered_at, id",
            args,
        ).fetchall()

    def first_attempts_per_day(
        self,
        profile_ids: list[int] | None = None,
        *,
        exercise: str | None = None,
        since: float | None = None,
    ) -> dict[str, int]:
        """
        Count the questions first answered on each day, in local time,
        counting the days in the database.

        Parameters
        ----------
        profile_ids : list of int or None, default None
            The profiles to count; None for all of them.
        exercise : str or None, default None
            Only this exercise's questions; None for every exercise.
            Keyword-only.
        since : float or None, default None
            Only answers from this time on, in seconds since the epoch.
            Keyword-only.

        Returns
        -------
        dict of str to int
            The number of first answers on each day that has any, by the
            day as "YYYY-MM-DD".

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> for attempt_no in (1, 2, 1):
        ...     db.add_attempt(
        ...         ada.id,
        ...         exercise="NoteNames",
        ...         item_key="k",
        ...         attempt_no=attempt_no,
        ...         answer="C",
        ...         correct=True,
        ...         duration_ms=900,
        ...         answered_at=86_400.0 * 100 + 43_200,
        ...     )
        >>> list(
        ...     db.first_attempts_per_day(
        ...         [ada.id]
        ...     ).values()
        ... )  # the second try of a question is not counted
        [2]
        """
        where, args = self._scope(
            profile_ids,
            exercise=exercise,
            time_column="answered_at",
            since=since,
        )
        rows = self.conn.execute(
            "SELECT date(answered_at, 'unixepoch', 'localtime') AS day, "
            "count(*) FROM attempts "
            f"WHERE {where} AND attempt_no = 1 GROUP BY day",
            args,
        ).fetchall()
        return {day: count for day, count in rows}

    def strained_items(
        self,
        profile_ids: list[int] | None = None,
        *,
        exercise: str | None = None,
        since: float | None = None,
        min_strain: float = 0.0,
        limit: int = 10,
    ) -> list[sqlite3.Row]:
        """
        Return the questions that need most practice, the same question
        from different profiles counted together.

        Parameters
        ----------
        profile_ids : list of int or None, default None
            The profiles to include; every profile if None.
        exercise : str or None, default None
            Only this exercise (its class name); every exercise if None.
            Keyword-only.
        since : float or None, default None
            Only questions last seen from this timestamp on; the whole
            history if None. Keyword-only.
        min_strain : float, default 0.0
            Leave out questions with less strain than this.
            Keyword-only.
        limit : int, default 10
            The most questions to return. Keyword-only.

        Returns
        -------
        list of sqlite3.Row
            Each question's exercise, key, average strain, times seen,
            wrong attempts and stored payload, most strained first.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> for key, strain in (
        ...     ("easy", 0.5),
        ...     ("hard", 4.0),
        ... ):
        ...     item = ItemRecord(
        ...         strain,
        ...         seen=1,
        ...         first_try_right=0,
        ...         wrong_attempts=1,
        ...         total_first_ms=1000,
        ...         last_seen=1.0,
        ...         signature="s",
        ...         payload="{}",
        ...     )
        ...     db.save_item(
        ...         ada.id,
        ...         exercise="NoteNames",
        ...         item_key=key,
        ...         item=item,
        ...     )
        >>> [
        ...     r["item_key"]
        ...     for r in db.strained_items(
        ...         [ada.id], min_strain=1.0
        ...     )
        ... ]
        ['hard']
        """
        where, args = self._scope(
            profile_ids,
            exercise=exercise,
            time_column="last_seen",
            since=since,
        )
        return self.conn.execute(
            "SELECT exercise, item_key, AVG(strain) AS strain, SUM(seen) AS"
            " seen, SUM(wrong_attempts) AS wrong, "
            "MAX(payload) AS payload FROM items "
            "WHERE "
            f"{where}"
            " GROUP BY exercise, item_key HAVING SUM(seen) > 0 AND "
            "AVG(strain) >= ? "
            "ORDER BY strain DESC, wrong DESC LIMIT ?",
            (*args, min_strain, limit),
        ).fetchall()

    # -- for browsing
    # ------------------------------------------------------------------

    def count_attempts(
        self,
        profile_id: int,
        *,
        exercise: str | None = None,
        since: float | None = None,
        until: float | None = None,
    ) -> int:
        """
        Return how many answers a profile has given, optionally of one
        exercise and within a period.

        Parameters
        ----------
        profile_id : int
            The profile's id.
        exercise : str or None, default None
            Count only answers to this exercise (a class name); all
            exercises if None. Keyword-only.
        since : float or None, default None
            Count only answers given at or after this time (a
            timestamp). Keyword-only.
        until : float or None, default None
            Count only answers given before this time (a timestamp).
            Keyword-only.

        Returns
        -------
        int
            The number of answers, wrong ones included.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> db.count_attempts(ada.id)
        0
        >>> for t in (1.0, 5.0, 9.0):
        ...     db.add_attempt(
        ...         ada.id,
        ...         exercise="NoteNames",
        ...         item_key="k",
        ...         attempt_no=1,
        ...         answer="C",
        ...         correct=True,
        ...         duration_ms=1000,
        ...         answered_at=t,
        ...     )
        >>> db.count_attempts(
        ...     ada.id, since=2.0, until=9.0
        ... # from the start of the period up to, not including, its end
        ... )
        1
        """
        where, args = self._attempt_scope(
            profile_id,
            exercise=exercise,
            since=since,
            until=until,
        )
        return self.conn.execute(
            f"SELECT COUNT(*) FROM attempts a WHERE {where}",
            args,
        ).fetchone()[0]

    @staticmethod
    def _attempt_scope(
        profile_id: int,
        *,
        exercise: str | None,
        since: float | None,
        until: float | None,
        newest_first: bool = False,
    ) -> tuple[str, list[int | str | float]]:
        """
        Build the WHERE clause that picks one profile's answers,
        optionally of one exercise and within a period.

        Parameters
        ----------
        profile_id : int
            The profile's id.
        exercise : str or None
            The exercise to keep, or None for all. Keyword-only.
        since : float or None
            The earliest time to keep, or None. Keyword-only.
        until : float or None
            The time before which to keep, or None. Keyword-only.
        newest_first : bool, default False
            For a query that reads the newest answers first and stops at
            a limit: the profile is matched without an index
            (written `+a.profile_id`), so SQLite walks the table from
            its newest answer and stops there, instead of finding
            every answer the profile has through an index and sorting
            them. Keyword-only.

        Returns
        -------
        tuple of (str, list)
            The clause, which refers to the `attempts` table as `a`, and
            its parameters. Only fixed text goes into the clause;
            every value is a parameter.

        Examples
        --------
        >>> Database._attempt_scope(
        ...     1,
        ...     exercise="NoteNames",
        ...     since=None,
        ...     until=5.0,
        ... )
        ('a.profile_id = ? AND a.exercise = ? AND a.answered_at < ?',
        [1, 'NoteNames', 5.0])
        >>> Database._attempt_scope(
        ...     1,
        ...     exercise=None,
        ...     since=None,
        ...     until=None,
        ...     newest_first=True,
        ... )
        ('+a.profile_id = ?', [1])
        """
        clauses = ["+a.profile_id = ?" if newest_first else "a.profile_id = ?"]
        args: list[int | str | float] = [profile_id]
        if exercise:
            clauses.append("a.exercise = ?")
            args.append(exercise)
        if since is not None:
            clauses.append("a.answered_at >= ?")
            args.append(since)
        if until is not None:
            clauses.append("a.answered_at < ?")
            args.append(until)
        return " AND ".join(clauses), args

    def attempt_rows(
        self,
        profile_id: int,
        *,
        limit: int = 10000,
        exercise: str | None = None,
        since: float | None = None,
        until: float | None = None,
    ) -> list[sqlite3.Row]:
        """
        Return the newest answers first, each with the stored question
        it was an answer to (if that is still known).

        Parameters
        ----------
        profile_id : int
            The profile's id.
        limit : int, default 10000
            The most rows to return. Keyword-only.
        exercise : str or None, default None
            Return only answers to this exercise (a class name); all
            exercises if None. Keyword-only.
        since : float or None, default None
            Return only answers given at or after this time (a
            timestamp). Keyword-only.
        until : float or None, default None
            Return only answers given before this time (a timestamp).
            Keyword-only.

        Returns
        -------
        list of sqlite3.Row
            Each answer's time, exercise, question key, answer,
            correctness, attempt number, duration, question payload,
            and the question's current due timestamp under the active
            scheduler (NULL if unscheduled).

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> for t in (1.0, 2.0):
        ...     db.add_attempt(
        ...         ada.id,
        ...         exercise="NoteNames",
        ...         item_key="k",
        ...         attempt_no=1,
        ...         answer="C",
        ...         correct=True,
        ...         duration_ms=1000,
        ...         answered_at=t,
        ...     )
        >>> [
        ...     r["answered_at"]
        ...     for r in db.attempt_rows(ada.id)
        ... ]
        [2.0, 1.0]
        >>> [
        ...     r["answered_at"]
        ...     for r in db.attempt_rows(
        ...         ada.id, since=1.5
        ...     )
        ... ]
        [2.0]
        """
        where, args = self._attempt_scope(
            profile_id,
            exercise=exercise,
            since=since,
            until=until,
            newest_first=exercise
            # with an exercise, its index finds its few answers faster
            # than walking them all
            is None,
        )
        return self.conn.execute(
            f"SELECT {_ANSWER_COLUMNS} FROM attempts a {_ANSWER_JOINS} "
            f"WHERE {where} ORDER BY a.id DESC LIMIT ?",
            [*args, limit],
        ).fetchall()

    def answer_window(
        self,
        profile_id: int,
        *,
        limit: int,
    ) -> tuple[int, int, int]:
        """
        Capture the range of attempts for a database browser session.

        Parameters
        ----------
        profile_id : int
            The profile whose answers are being browsed.
        limit : int
            The number of recent attempts to include. Keyword-only.

        Returns
        -------
        tuple of int
            The profile's total count and inclusive lower and upper IDs
            for its newest `limit` attempts. Later inserts are excluded.

        Examples
        --------
        >>> db = Database()
        >>> db.answer_window(db.add_profile("Ada").id, limit=100)
        (0, 0, 0)
        """
        total, newest = self.conn.execute(
            "SELECT COUNT(*), COALESCE(MAX(id), 0) FROM attempts "
            "WHERE profile_id = ?",
            (profile_id,),
        ).fetchone()
        oldest = 0
        if total > limit:
            oldest = self.conn.execute(
                "SELECT id FROM attempts WHERE +profile_id = ? AND id <= ? "
                "ORDER BY id DESC LIMIT 1 OFFSET ?",
                (profile_id, newest, limit - 1),
            ).fetchone()[0]
        return total, oldest, newest

    def answer_page(
        self,
        profile_id: int,
        *,
        id_range: tuple[int, int],
        offset: int,
        limit: int,
    ) -> list[sqlite3.Row]:
        """
        Read answer details for a slice of the browser's history.

        Parameters
        ----------
        profile_id : int
            The profile whose answers are being browsed.
        id_range : tuple of int
            Inclusive ID bounds from `answer_window`. Keyword-only.
        offset : int
            The number of rows to skip. Keyword-only.
        limit : int
            The maximum size of this page. Keyword-only.

        Returns
        -------
        list of sqlite3.Row
            Up to `limit` answers starting at `offset`, newest time
            first. The insertion ID breaks ties within a timestamp.

        Examples
        --------
        >>> db = Database()
        >>> pid = db.add_profile("Ada").id
        >>> _, low, high = db.answer_window(pid, limit=100)
        >>> bounds = (low, high)
        >>> db.answer_page(pid, id_range=bounds, offset=0, limit=64)
        []
        """
        return self.conn.execute(
            f"SELECT {_ANSWER_COLUMNS} FROM ("
            "SELECT * FROM attempts WHERE profile_id = ? "
            "AND id BETWEEN ? AND ? ORDER BY answered_at DESC, id DESC "
            "LIMIT ? OFFSET ?) a "
            f"{_ANSWER_JOINS} ORDER BY a.answered_at DESC, a.id DESC",
            (profile_id, *id_range, limit, offset),
        ).fetchall()

    def item_rows(
        self,
        profile_id: int,
        *,
        limit: int = 10000,
    ) -> list[sqlite3.Row]:
        """
        Return what is known about each of a profile's questions, the
        most strained first.

        Parameters
        ----------
        profile_id : int
            The profile's id.
        limit : int, default 10000
            The most rows to return. Keyword-only.

        Returns
        -------
        list of sqlite3.Row
            Every column of each question's record and the active
            scheduler's due timestamp, or NULL if unscheduled.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> db.item_rows(ada.id)
        []
        """
        return self.conn.execute(
            "SELECT i.*, s.due FROM items i JOIN profiles p ON p.id = "
            "i.profile_id "
            "LEFT JOIN review_schedules s ON (s.profile_id, s.exercise, "
            "s.item_key, s.scheduler) "
            "= (i.profile_id, i.exercise, i.item_key, p.scheduler) "
            "WHERE i.profile_id = ? ORDER BY i.strain DESC, i.last_seen "
            "DESC LIMIT ?",
            (profile_id, limit),
        ).fetchall()

    def profile_rows(self) -> list[sqlite3.Row]:
        """
        Return every profile with how many answers and questions it has.

        Returns
        -------
        list of sqlite3.Row
            Each profile's id, name, creation time, number of answers
            and number of questions, sorted by name.

        Examples
        --------
        >>> db = Database()
        >>> _ = db.add_profile("Ada")
        >>> [
        ...     (
        ...         r["name"],
        ...         r["attempts"],
        ...         r["questions"],
        ...     )
        ...     for r in db.profile_rows()
        ... ]
        [('Ada', 0, 0)]
        """
        return self.conn.execute(
            "SELECT p.id, p.name, p.created_at, (SELECT COUNT(*) FROM "
            "attempts a WHERE a.profile_id = p.id) AS attempts, "
            "(SELECT COUNT(*) FROM items i WHERE i.profile_id = p.id) AS "
            "questions FROM profiles p "
            "ORDER BY p.name COLLATE NOCASE",
        ).fetchall()

    def replay_candidates(
        self,
        profile_id: int,
        *,
        exercise: str,
        signature: str,
        hardest: int = 25,
        random_extra: int = 10,
    ) -> list[ItemRecord]:
        """
        Return questions asked before under these same settings: the
        ones that need most practice, plus a few at random.

        Parameters
        ----------
        profile_id : int
            The profile's id.
        exercise : str
            The exercise's class name. Keyword-only.
        signature : str
            The exercise's current settings signature; only questions
            asked under it qualify. Keyword-only.
        hardest : int, default 25
            How many of the most strained questions to include.
            Keyword-only.
        random_extra : int, default 10
            How many more to pick at random. Keyword-only.

        Returns
        -------
        list of ItemRecord
            The questions, each at most once.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> item = ItemRecord(
        ...     3.0,
        ...     seen=1,
        ...     first_try_right=0,
        ...     wrong_attempts=1,
        ...     total_first_ms=1000,
        ...     last_seen=1.0,
        ...     signature="s1",
        ...     payload="{}",
        ... )
        >>> db.save_item(
        ...     ada.id,
        ...     exercise="NoteNames",
        ...     item_key="k",
        ...     item=item,
        ... )
        >>> [
        ...     row_.item_key
        ...     for row_ in db.replay_candidates(
        ...         ada.id,
        ...         exercise="NoteNames",
        ...         signature="s1",
        ...     )
        ... ]
        ['k']
        >>> db.replay_candidates(
        ...     ada.id,
        ...     exercise="NoteNames",
        ...     signature="other settings",
        ... )
        []
        """
        base = (
            "FROM items WHERE profile_id = ? AND exercise = ? AND "
            "signature = ?"
        )
        args = (profile_id, exercise, signature)
        rows = self.conn.execute(
            f"SELECT * {base} ORDER BY strain DESC, last_seen ASC LIMIT ?",
            (*args, hardest),
        ).fetchall()
        rows += self.conn.execute(
            f"SELECT * {base} ORDER BY RANDOM() LIMIT ?",
            (*args, random_extra),
        ).fetchall()
        seen, out = set(), []
        for r in rows:
            if r["item_key"] not in seen:
                seen.add(r["item_key"])
                out.append(self._item(r))
        return out

    @staticmethod
    def _item(r: sqlite3.Row) -> ItemRecord:
        """
        Turn a row of the items table into an `ItemRecord`.

        Parameters
        ----------
        r : sqlite3.Row
            A row with every column of the items table.

        Returns
        -------
        ItemRecord
            The same data as a record.

        Examples
        --------
        >>> db = Database()
        >>> ada = db.add_profile("Ada")
        >>> item = ItemRecord(
        ...     1.0,
        ...     seen=2,
        ...     first_try_right=1,
        ...     wrong_attempts=0,
        ...     total_first_ms=10,
        ...     last_seen=5.0,
        ...     signature="s",
        ...     payload="{}",
        ... )
        >>> db.save_item(
        ...     ada.id,
        ...     exercise="NoteNames",
        ...     item_key="k",
        ...     item=item,
        ... )
        >>> row = db.conn.execute(
        ...     "SELECT * FROM items"
        ... ).fetchone()
        >>> Database._item(row).item_key
        'k'
        """
        return ItemRecord(
            r["strain"],
            seen=r["seen"],
            first_try_right=r["first_try_right"],
            wrong_attempts=r["wrong_attempts"],
            total_first_ms=r["total_first_ms"],
            last_seen=r["last_seen"],
            signature=r["signature"],
            payload=r["payload"],
            item_key=r["item_key"],
        )
