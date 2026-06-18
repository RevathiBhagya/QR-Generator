"""
database.py
------------
Handles all SQLite database operations for storing QR code generation
history: type, content encoded, color used, file path, and timestamp.
"""

import csv
import sqlite3
from datetime import datetime


class QRDatabase:
    """Lightweight SQLite wrapper for the QR Code Generator history table."""

    def __init__(self, db_path: str = "qr_history.db"):
        self.db_path = db_path
        self._create_table()

    def _connect(self):
        # check_same_thread=False allows safe use from Tkinter callbacks
        return sqlite3.connect(self.db_path, check_same_thread=False)

    def _create_table(self):
        """Create the history table if it does not already exist."""
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS qr_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    qr_type    TEXT NOT NULL,
                    content    TEXT NOT NULL,
                    fill_color TEXT,
                    file_path  TEXT,
                    created_at TEXT NOT NULL
                )
            """)
            conn.commit()

    def add_record(self, qr_type: str, content: str, fill_color: str, file_path: str) -> None:
        """Insert a new QR code generation record."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO qr_history (qr_type, content, fill_color, file_path, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (qr_type, content, fill_color, file_path, timestamp)
            )
            conn.commit()

    def fetch_all(self) -> list:
        """Return all history records, most recent first."""
        with self._connect() as conn:
            cursor = conn.execute(
                "SELECT id, qr_type, content, fill_color, file_path, created_at "
                "FROM qr_history ORDER BY id DESC"
            )
            return cursor.fetchall()

    def export_to_csv(self, csv_path: str) -> int:
        """Export the entire history table to a CSV file. Returns row count."""
        records = self.fetch_all()
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "qr_type", "content", "fill_color", "file_path", "created_at"])
            writer.writerows(records)
        return len(records)

    def clear_history(self) -> None:
        """Delete all history records."""
        with self._connect() as conn:
            conn.execute("DELETE FROM qr_history")
            conn.commit()
