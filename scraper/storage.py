"""Память бота: какие объявления он уже видел.

Без этого при каждом запуске бот присылал бы одни и те же объявления.
Используем SQLite — это просто файл на диске, никакой отдельный сервер
БД ставить не нужно, модуль sqlite3 уже встроен в Python.
"""

import sqlite3
import time


class Storage:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path)
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS seen (
                key        TEXT PRIMARY KEY,   -- "lalafo:115720230"
                url        TEXT,
                price_usd  INTEGER,
                first_seen INTEGER              -- unix-время первой встречи
            )
            """
        )
        self.conn.commit()

    def is_new(self, listing) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM seen WHERE key = ?", (listing.key,)
        ).fetchone()
        return row is None

    def mark_seen(self, listing) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO seen (key, url, price_usd, first_seen) "
            "VALUES (?, ?, ?, ?)",
            (listing.key, listing.url, listing.price_usd, int(time.time())),
        )
        self.conn.commit()

    def count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM seen").fetchone()[0]

    def is_empty(self) -> bool:
        """Первый ли это запуск. Если да — не спамим всей выдачей сразу."""
        return self.count() == 0
