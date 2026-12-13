"""FastAPI endpoints for a single-person journal on localhost."""
from __future__ import annotations

import csv
import io
import os
import secrets
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from moodmirror.nlp import COLORS, LABELS, ROOT, EmotionAnalyzer
from moodmirror.storage import JournalStore


class TextInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    content: str = Field(min_length=10, max_length=10000)

    @field_validator("content")
    @classmethod
    def meaningful_text(cls, value: str) -> str:
        if sum(character.isalpha() for character in value) < 5:
            raise ValueError("Please write a few words, with at least five letters.")
        return value


class EntryInput(TextInput):
    title: str = Field(default="", max_length=100)
    entry_date: date
    self_rating: int | None = Field(default=None, ge=1, le=5, strict=True)


class Correction(BaseModel):
    emotion: str | None = None

    @field_validator("emotion")
    @classmethod
    def known_emotion(cls, value):
        if value is not None and value not in (*LABELS, "uncertain"):
            raise ValueError("Choose a supported emotion, uncertain, or null to reset.")
        return value


def create_app(database_path: Path | None = None, training_csv: Path | None = None) -> FastAPI:
    app = FastAPI(title="MoodMirror", version="1.0.0", docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
    configured_csv = os.environ.get("MOODMIRROR_TRAIN_CSV")
    analyzer = EmotionAnalyzer(training_csv or (Path(configured_csv) if configured_csv else None))
    configured_database = os.environ.get("MOODMIRROR_DATABASE")
    store = JournalStore(database_path or (Path(configured_database) if configured_database else ROOT / "instance/journal.sqlite3"))
    token = secrets.token_urlsafe(32)
    app.state.store = store
    app.state.analyzer = analyzer

    @app.middleware("http")
    async def private_responses(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    def require_token(x_csrf_token: Annotated[str | None, Header()] = None):
        if not x_csrf_token or not secrets.compare_digest(token, x_csrf_token):
            raise HTTPException(403, "Reload MoodMirror before making changes.")

    @app.get("/")
    def index():
        return FileResponse(ROOT / "static/index.html")

    @app.get("/api/bootstrap")
    def bootstrap():
        return {"csrf_token": token, "model": analyzer.metadata, "colors": COLORS}

    @app.post("/api/analyze", dependencies=[Depends(require_token)])
    def analyze(payload: TextInput):
        return analyzer.analyze(payload.content)

    @app.get("/api/entries")
    def entries(q: str = Query(default="", max_length=200), emotion: str = ""):
        if emotion and emotion not in (*LABELS, "uncertain"):
            raise HTTPException(422, "Unknown emotion filter.")
        return {"entries": store.entries(q, emotion)}

    @app.post("/api/entries", status_code=201, dependencies=[Depends(require_token)])
    def create_entry(payload: EntryInput):
        # Recompute on the server; never trust scores supplied by the browser.
        analysis = analyzer.analyze(payload.content)
        return store.create(payload.title or "A moment to reflect", payload.content,
                            payload.entry_date.isoformat(), payload.self_rating, analysis)

    @app.delete("/api/entries/{entry_id}", status_code=204, dependencies=[Depends(require_token)])
    def delete_entry(entry_id: int):
        if not store.delete(entry_id):
            raise HTTPException(404, "Entry not found.")
        return Response(status_code=204)

    @app.patch("/api/entries/{entry_id}/emotion", dependencies=[Depends(require_token)])
    def correct_emotion(entry_id: int, payload: Correction):
        entry = store.correct(entry_id, payload.emotion)
        if entry is None:
            raise HTTPException(404, "Entry not found.")
        return entry

    @app.get("/api/summary")
    def summary(today: date):
        # The browser supplies the user's local date, avoiding UTC day-boundary errors.
        return store.summary(today)

    @app.get("/api/export")
    def export(format: Literal["json", "csv"] = "json"):
        rows = store.entries()
        if format == "json":
            return JSONResponse({"application": "MoodMirror", "entries": rows},
                                headers={"Content-Disposition": 'attachment; filename="moodmirror-journal.json"'})
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["id", "date", "title", "content", "self_rating", "predicted_emotion",
                         "your_emotion", "model_score", "model_version"])

        def safe_cell(value):
            # Protect exported cells from spreadsheet formula interpretation.
            return "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value

        for row in rows:
            writer.writerow([safe_cell(item) for item in [row["id"], row["entry_date"], row["title"],
                             row["content"], row["self_rating"], row["analysis"]["emotion"],
                             row["user_emotion"], row["analysis"]["score"], row["analysis"]["model_version"]]])
        return Response(output.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="moodmirror-journal.csv"'})

    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
    return app


app = create_app()
