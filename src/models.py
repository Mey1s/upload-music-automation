from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

ALLOWED_GENRES = ("Funk", "Soul", "Disco", "R&B")


class Genre(str, Enum):
    FUNK = "Funk"
    SOUL = "Soul"
    DISCO = "Disco"
    RNB = "R&B"

    @classmethod
    def from_str(cls, value: str) -> Genre:
        for g in cls:
            if g.value == value:
                return g
        raise ValueError(f"Invalid genre: {value}. Must be one of {ALLOWED_GENRES}")


class SongPrompt(BaseModel):
    genre: str
    title: str = Field(..., max_length=100)
    style_tags: str
    lyrics: str = Field(..., max_length=5000)
    mood: str
    tempo_hint: str

    @field_validator("genre")
    @classmethod
    def validate_genre(cls, v: str) -> str:
        Genre.from_str(v)
        return v

    def suno_style(self, vocalist_style: str) -> str:
        return f"{self.genre}, {self.style_tags}, {self.tempo_hint}, {vocalist_style}"


class PersonaState(BaseModel):
    persona_id: str
    seed_task_id: str
    seed_audio_id: str
    seed_genre: str
    created_at: datetime


class TrackManifestEntry(BaseModel):
    track_number: int
    genre: str
    title: str
    filename: str
    suno_task_id: str
    suno_audio_id: str
    wav_task_id: str | None = None
    status: Literal["pending", "generated", "downloaded", "failed"] = "pending"
    error: str | None = None


class AlbumManifest(BaseModel):
    album_name: str
    album_slug: str
    artist_name: str
    primary_genre: str
    created_at: datetime
    tracks: list[TrackManifestEntry] = Field(default_factory=list)


class AlbumMetadata(BaseModel):
    artist: str
    album: str
    primary_genre: str
    year: int
    songwriter: str
    composer: str
    tracks: list[dict]
