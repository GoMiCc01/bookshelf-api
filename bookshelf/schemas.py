"""Моделі запитів і відповідей (Pydantic перевіряє типи і повертає 422, якщо дані невірні)."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["want", "reading", "finished", "abandoned"]


class BookBase(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    authors: str = Field("", max_length=300)
    isbn: str | None = Field(None, max_length=20)
    olid: str | None = Field(None, max_length=40)
    cover_url: str | None = Field(None, max_length=300)
    pages: int | None = Field(None, ge=1, le=20000)
    publish_year: int | None = Field(None, ge=0, le=2100)


class BookCreate(BookBase):
    status: Status = "want"
    rating: int | None = Field(None, ge=1, le=5)


class BookUpdate(BaseModel):
    """Усі поля необов'язкові: змінюється тільки те, що передали."""
    title: str | None = Field(None, min_length=1, max_length=300)
    authors: str | None = Field(None, max_length=300)
    isbn: str | None = Field(None, max_length=20)
    cover_url: str | None = Field(None, max_length=300)
    pages: int | None = Field(None, ge=1, le=20000)
    publish_year: int | None = Field(None, ge=0, le=2100)
    status: Status | None = None
    rating: int | None = Field(None, ge=1, le=5)
    started_on: date | None = None
    finished_on: date | None = None


class Progress(BaseModel):
    current_page: int = Field(ge=0, le=20000)


class Book(BookBase):
    id: int
    status: Status
    rating: int | None
    current_page: int
    progress_percent: float | None
    started_on: date | None
    finished_on: date | None
    created_at: str
    updated_at: str


class BookList(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[Book]


class NoteCreate(BaseModel):
    kind: Literal["note", "quote"] = "note"
    text: str = Field(min_length=1, max_length=2000)
    page: int | None = Field(None, ge=0, le=20000)


class Note(NoteCreate):
    id: int
    book_id: int
    created_at: str
