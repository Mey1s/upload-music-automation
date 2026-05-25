from __future__ import annotations

GENRE_GUIDANCE: dict[str, str] = {
    "Funk": (
        "P-Funk, jazz-funk, slap bass, horn stabs, syncopated groove, "
        "tight drums, wah guitar optional"
    ),
    "Soul": (
        "Motown-influenced, gospel touches, warm keys, emotional vocals, "
        "live feel, rich harmonies"
    ),
    "Disco": (
        "four-on-the-floor, string hooks, hi-hats, dancefloor energy, "
        "1970s-80s disco feel, uplifting"
    ),
    "R&B": (
        "smooth contemporary R&B, neo-soul chords, laid-back or mid-tempo groove, "
        "polished production, intimate lyrics"
    ),
}

SEED_LYRICS: dict[str, tuple[str, str, str]] = {
    "Soul": (
        "Soul Seed",
        "Soul, warm keys, emotional vocals, live drums, rich harmonies",
        "[Verse]\nLate night city glow on my window pane\n"
        "Heart been searching for a love that feels the same\n"
        "[Chorus]\nHold me close when the world gets cold\n"
        "Your love is the fire in my soul\n",
    ),
    "Funk": (
        "Funk Seed",
        "Funk, slap bass, horn stabs, syncopated groove, tight drums",
        "[Verse]\nStep on the one, let the pocket move your feet\n"
        "Brass in the air, everybody feel the heat\n"
        "[Chorus]\nGet up, get down, let the funk take control\n"
        "Shake the floor, let it burn in your soul\n",
    ),
    "Disco": (
        "Disco Seed",
        "Disco, four-on-the-floor, string hooks, hi-hats, dancefloor energy",
        "[Verse]\nMirror ball spinning under neon lights\n"
        "Dancing through the rhythm of the Saturday night\n"
        "[Chorus]\nStay on the floor till the morning sun\n"
        "Disco fever, we are the only ones\n",
    ),
    "R&B": (
        "R&B Seed",
        "R&B, neo-soul chords, smooth groove, polished production",
        "[Verse]\nSoft light falling on your silhouette\n"
        "Every word you whisper I won't forget\n"
        "[Chorus]\nStay with me through the quiet hours\n"
        "Love me slow like summer flowers\n",
    ),
}
