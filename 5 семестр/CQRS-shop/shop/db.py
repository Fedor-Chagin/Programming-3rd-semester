"""Одинаковый API доступа к PostgreSQL и локальной SQLite."""
import os
import re
import sqlite3
from pathlib import Path
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
DATABASE_URL = os.getenv("DATABASE_URL", "")
SQLITE_PATH = Path(os.getenv("SQLITE_PATH", str(ROOT / "data" / "shop.sqlite3")))
POSTGRES = DATABASE_URL.startswith(("postgresql://", "postgres://"))


class Database:
    def __init__(self, connection):
        self.connection = connection

    def sql(self, statement):
        if POSTGRES:
            return statement.replace("?", "%s")
        return re.sub(r"\b(write|read)\.", r"\1_", statement)

    def execute(self, statement, params=()):
        cursor = self.connection.cursor()
        cursor.execute(self.sql(statement), params)
        return cursor

    def many(self, statement, rows):
        cursor = self.connection.cursor()
        cursor.executemany(self.sql(statement), rows)
        return cursor

    def one(self, statement, params=()):
        row = self.execute(statement, params).fetchone()
        return dict(row) if row is not None else None

    def all(self, statement, params=()):
        return [dict(row) for row in self.execute(statement, params).fetchall()]


@contextmanager
def transaction(write=False):
    if POSTGRES:
        import psycopg
        from psycopg.rows import dict_row
        connection = psycopg.connect(DATABASE_URL, row_factory=dict_row)
    else:
        SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(SQLITE_PATH, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=30000")
        connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield Database(connection)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
