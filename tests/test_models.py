import pytest

from src.config import Settings
from src.models import Genre, SongPrompt


def test_genre_validation():
    assert Genre.from_str("Funk").value == "Funk"
    assert Genre.from_str("R&B").value == "R&B"
    with pytest.raises(ValueError):
        Genre.from_str("Rock")


def test_assign_genres_round_robin():
    s = Settings(genres=["Funk", "Soul", "Disco", "R&B"], genre_rotation="round_robin")
    assert s.assign_genres(6) == ["Funk", "Soul", "Disco", "R&B", "Funk", "Soul"]


def test_assign_genres_random_reproducible():
    s = Settings(genres=["Funk", "Soul"], genre_rotation="random")
    a = s.assign_genres(5, seed=1)
    b = s.assign_genres(5, seed=1)
    assert a == b


def test_song_prompt_suno_style():
    p = SongPrompt(
        genre="Soul",
        title="Test",
        style_tags="warm keys",
        lyrics="[Verse]\nHello",
        mood="warm",
        tempo_hint="90 BPM",
    )
    style = p.suno_style("consistent vocalist")
    assert style.startswith("Soul,")
    assert "consistent vocalist" in style
