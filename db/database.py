"""Pengelolaan koneksi dan batas transaksi SQLite.

Pemanggil harus memberikan path database secara eksplisit. Modul ini tidak
memilih atau membuka file database aplikasi secara implisit.
"""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator


def connect_database(database_path: str | Path) -> sqlite3.Connection:
    """Buka koneksi SQLite dengan foreign key aktif dan autocommit eksplisit."""
    connection = sqlite3.connect(
        str(database_path),
        timeout=10,
        isolation_level=None,
        check_same_thread=False,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(connection: sqlite3.Connection) -> None:
    """Buat skema pada koneksi yang diberikan menggunakan db/schema.sql."""
    schema_path = Path(__file__).with_name("schema.sql")
    connection.executescript(schema_path.read_text(encoding="utf-8"))
    from db.repository import migrasi_schema_tahap_dua

    migrasi_schema_tahap_dua(connection)


@contextmanager
def transaksi(connection: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Jalankan satu operasi tulis dengan lock awal dan rollback penuh."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield connection
    except BaseException:
        connection.rollback()
        raise
    else:
        try:
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
