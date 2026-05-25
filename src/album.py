from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.config import Settings
from src.models import AlbumManifest, AlbumMetadata, TrackManifestEntry


def slugify(name: str) -> str:
    s = name.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s_-]+", "-", s)
    return s.strip("-") or "album"


def sanitize_filename(title: str) -> str:
    invalid = r'[\\/:*?"\'<>|]'
    return re.sub(invalid, "", title).strip() or "track"


def track_filename(track_number: int, title: str) -> str:
    return f"{track_number:02d} - {sanitize_filename(title)}.wav"


def album_dir(settings: Settings, album_name: str) -> Path:
    return settings.output_dir / slugify(album_name)


def manifest_path(album_path: Path) -> Path:
    return album_path / "manifest.json"


def load_manifest(album_path: Path) -> AlbumManifest | None:
    path = manifest_path(album_path)
    if not path.exists():
        return None
    return AlbumManifest.model_validate_json(path.read_text())


def save_manifest(album_path: Path, manifest: AlbumManifest) -> None:
    album_path.mkdir(parents=True, exist_ok=True)
    manifest_path(album_path).write_text(manifest.model_dump_json(indent=2))


def init_manifest(settings: Settings, album_name: str) -> tuple[Path, AlbumManifest]:
    path = album_dir(settings, album_name)
    path.mkdir(parents=True, exist_ok=True)
    manifest = AlbumManifest(
        album_name=album_name,
        album_slug=slugify(album_name),
        artist_name=settings.artist_name,
        primary_genre=settings.album_genre,
        created_at=datetime.now(),
    )
    save_manifest(path, manifest)
    return path, manifest


def update_track_manifest(
    manifest: AlbumManifest, entry: TrackManifestEntry
) -> None:
    for i, t in enumerate(manifest.tracks):
        if t.track_number == entry.track_number:
            manifest.tracks[i] = entry
            return
    manifest.tracks.append(entry)
    manifest.tracks.sort(key=lambda x: x.track_number)


def is_track_complete(entry: TrackManifestEntry) -> bool:
    return entry.status == "downloaded"


def write_metadata(settings: Settings, album_path: Path, manifest: AlbumManifest) -> Path:
    meta = AlbumMetadata(
        artist=settings.artist_name,
        album=manifest.album_name,
        primary_genre=manifest.primary_genre,
        year=datetime.now().year,
        songwriter=settings.songwriter_name or settings.artist_name,
        composer=settings.composer_name or settings.artist_name,
        tracks=[
            {
                "title": t.title,
                "genre": t.genre,
                "filename": t.filename,
                "songwriter": settings.songwriter_name or settings.artist_name,
                "composer": settings.composer_name or settings.artist_name,
            }
            for t in manifest.tracks
            if t.status == "downloaded"
        ],
    )
    path = album_path / "metadata.json"
    path.write_text(meta.model_dump_json(indent=2))
    return path


def ensure_cover(album_path: Path, album_name: str, cover_source: Path | None = None) -> Path:
    dest = album_path / "cover.jpg"
    if cover_source and cover_source.exists():
        from shutil import copy2

        copy2(cover_source, dest)
        return dest
    if dest.exists():
        return dest

    img = Image.new("RGB", (3000, 3000), color=(30, 25, 45))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 120)
    except OSError:
        font = ImageFont.load_default()
    draw.text((150, 1350), album_name[:40], fill=(255, 220, 120), font=font)
    img.save(dest, "JPEG", quality=95)
    return dest
