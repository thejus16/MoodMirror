"""SQLite persistence and daily summaries. Each operation owns its connection."""
from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


class JournalStore:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL, content TEXT NOT NULL,
                entry_date TEXT NOT NULL, created_at TEXT NOT NULL,
                self_rating INTEGER, user_emotion TEXT,
                analysis TEXT NOT NULL
            )""")

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def decode(row) -> dict:
        entry = dict(row)
        entry["analysis"] = json.loads(entry["analysis"])
        entry["effective_emotion"] = entry["user_emotion"] or entry["analysis"]["emotion"]
        return entry

    def create(self, title: str, content: str, entry_date: str, self_rating: int | None,
               analysis: dict, user_emotion: str | None = None) -> dict:
        with self.connection() as db:
            cursor = db.execute(
                "INSERT INTO entries (title,content,entry_date,created_at,self_rating,user_emotion,analysis) VALUES (?,?,?,?,?,?,?)",
                (title, content, entry_date, datetime.now(timezone.utc).isoformat(),
                 self_rating, user_emotion, json.dumps(analysis)),
            )
            return self.decode(db.execute("SELECT * FROM entries WHERE id=?", (cursor.lastrowid,)).fetchone())

    def entries(self, query: str = "", emotion: str = "") -> list[dict]:
        with self.connection() as db:
            rows = db.execute("SELECT * FROM entries ORDER BY entry_date DESC, id DESC").fetchall()
        entries = [self.decode(row) for row in rows]
        if query:
            entries = [e for e in entries if query.casefold() in (e["title"] + " " + e["content"]).casefold()]
        if emotion:
            entries = [e for e in entries if e["effective_emotion"] == emotion]
        return entries

    def delete(self, entry_id: int) -> bool:
        with self.connection() as db:
            return db.execute("DELETE FROM entries WHERE id=?", (entry_id,)).rowcount > 0

    def correct(self, entry_id: int, emotion: str | None) -> dict | None:
        with self.connection() as db:
            db.execute("UPDATE entries SET user_emotion=? WHERE id=?", (emotion, entry_id))
            row = db.execute("SELECT * FROM entries WHERE id=?", (entry_id,)).fetchone()
            return self.decode(row) if row else None

    def summary(self, today: date) -> dict:
        entries = self.entries()
        window_start = today - timedelta(days=13)
        recent = [e for e in entries if window_start.isoformat() <= e["entry_date"] <= today.isoformat()]
        distribution = Counter(e["effective_emotion"] for e in recent)
        groups: dict[str, list[dict]] = defaultdict(list)
        for entry in recent:
            groups[entry["entry_date"]].append(entry)
        timeline = []
        for offset in range(14):
            day = (window_start + timedelta(days=offset)).isoformat()
            ratings = [e["self_rating"] for e in groups[day] if e["self_rating"] is not None]
            timeline.append({"date": day, "entries": len(groups[day]),
                             "rating": round(sum(ratings) / len(ratings), 2) if ratings else None})
        dates = {e["entry_date"] for e in entries if e["entry_date"] <= today.isoformat()}
        cursor = today if today.isoformat() in dates else today - timedelta(days=1)
        streak = 0
        while cursor.isoformat() in dates:
            streak += 1
            cursor -= timedelta(days=1)
        classified = {emotion: count for emotion, count in distribution.items() if emotion != "uncertain"}
        largest = max(classified.values(), default=0)
        leaders = sorted(emotion for emotion, count in classified.items() if count == largest)
        return {"total_entries": len(entries), "recent_entries": len(recent), "streak": streak,
                "total_words": sum(e["analysis"]["word_count"] for e in entries),
                "dominant_emotion": leaders[0] if len(leaders) == 1 else "mixed" if leaders else None,
                "distribution": dict(distribution), "timeline": timeline}
