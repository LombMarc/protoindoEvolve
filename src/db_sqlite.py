# db_sqlite.py
import os
import sqlite3
from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("SQLITE_PATH", "phono.db")
SCHEMA_PATH = os.getenv(
    "SQLITE_SCHEMA_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql"),
)


class SQLiteConnection:
    """
    Mimics the shape of the Neo4jConnection wrapper (connect/close/get_session)
    so app.py / models.py can be swapped between backends with minimal changes.
    """

    def __init__(self):
        self.db_path = DB_PATH
        self._conn = None

    def connect(self):
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON")
            self._init_schema()
        return self._conn

    def _init_schema(self):
        if os.path.exists(SCHEMA_PATH):
            with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
                self._conn.executescript(f.read())
            self._conn.commit()

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

    def get_session(self):
        return SQLiteSession(self.connect())


class SQLiteSession:
    """
    Minimal stand-in for a neo4j Session so existing call sites can keep
    writing `with conn.get_session() as session: session.run(query, **params)`.
    Commits on clean exit, rolls back on exception.
    """

    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is None:
            self.connection.commit()
        else:
            self.connection.rollback()
        return False

    def run(self, query, **params):
        cur = self.connection.cursor()
        cur.execute(query, params)
        return SQLiteResult(cur)


class SQLiteResult:
    """Mimics neo4j's Result: iterable of records, plus .single()."""

    def __init__(self, cursor):
        self.cursor = cursor
        self._rows = None

    def _fetch(self):
        if self._rows is None:
            try:
                self._rows = [SQLiteRecord(dict(r)) for r in self.cursor.fetchall()]
            except sqlite3.ProgrammingError:
                # e.g. cursor from an INSERT with no RETURNING clause
                self._rows = []
        return self._rows

    def single(self):
        rows = self._fetch()
        return rows[0] if rows else None

    def __iter__(self):
        return iter(self._fetch())

    @property
    def lastrowid(self):
        return self.cursor.lastrowid


class SQLiteRecord:
    """Mimics neo4j's Record: supports .data() and item access."""

    def __init__(self, data):
        self._data = data

    def data(self):
        return self._data

    def __getitem__(self, key):
        return self._data[key]


# Global instance, same usage pattern as db.py's `conn`
conn = SQLiteConnection()