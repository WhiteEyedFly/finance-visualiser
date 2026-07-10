"""
Shared MySQL connection helper for the Streamlit and Tkinter apps.

Configure via environment variables (recommended), e.g. on macOS/Linux:

    export FINANCE_DB_HOST=localhost
    export FINANCE_DB_PORT=3306
    export FINANCE_DB_USER=root
    export FINANCE_DB_PASSWORD=your_password
    export FINANCE_DB_NAME=personal_finance

Or create a `.env` file next to this script (see README) and it will be
picked up automatically if python-dotenv is installed. Falls back to
sensible localhost defaults if nothing is set.
"""
import os
from contextlib import contextmanager

import mysql.connector

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

DB_CONFIG = {
    "host": os.environ.get("FINANCE_DB_HOST", "localhost"),
    "port": int(os.environ.get("FINANCE_DB_PORT", 3306)),
    "user": os.environ.get("FINANCE_DB_USER", "root"),
    "password": os.environ.get("FINANCE_DB_PASSWORD", ""),
    "database": os.environ.get("FINANCE_DB_NAME", "personal_finance"),
}


@contextmanager
def get_connection():
    conn = mysql.connector.connect(**DB_CONFIG)
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def get_cursor(dictionary=True, commit=False):
    """Yields a cursor; commits automatically if commit=True and no error occurs."""
    with get_connection() as conn:
        cur = conn.cursor(dictionary=dictionary)
        try:
            yield cur
            if commit:
                conn.commit()
        finally:
            cur.close()


def test_connection() -> tuple[bool, str]:
    try:
        with get_connection():
            return True, "Connected OK"
    except Exception as e:  # noqa: BLE001
        return False, str(e)
