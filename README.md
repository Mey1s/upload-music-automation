# Funk / Soul / Disco / R&B Album Automation

Automated pipeline that:

1. Uses **local Ollama (Gemma 4)** to generate random song prompts across **Funk, Soul, Disco, and R&B**
2. Generates music via **[sunoapi.org](https://sunoapi.org/)** with a **consistent vocalist** (Suno Persona)
3. Converts tracks to **WAV** and packages an album
4. Uploads to **DistroKid** via **Playwright** browser automation

## Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com/) with Gemma 4: `ollama pull gemma4:e4b`
- [Suno API key](https://sunoapi.org/api-key)
- DistroKid account
- Playwright Chromium: `playwright install chromium`

## Setup

```bash
cd upload-music-automation
python -m venv .venv
source .venv/bin/activate
pip install -e .
playwright install chromium
cp .env.example .env
# Edit .env: SUNO_API_KEY, ARTIST_NAME, SONGWRITER_NAME, COMPOSER_NAME
```

## Usage

### 1. Create vocalist persona (one-time)

```bash
music-automation init-persona
# Optional: --seed-genre Funk
```

### 2. Generate album

```bash
music-automation generate-album --album-name "Midnight Groove Vol. 1" --tracks 8
```

Genres rotate round-robin by default: Funk → Soul → Disco → R&B → repeat.

```bash
# Random genre per track
music-automation generate-album --album-name "My Album" --rotation random --seed 42

# Test without API spend
music-automation generate-album --album-name "Test" --tracks 2 --dry-run
```

### 3. Upload to DistroKid

```bash
music-automation upload --album-dir output/albums/midnight-groove-vol-1
```

First run opens a browser — log in to DistroKid, then press Enter. Session is saved in `.distrokid-browser/`.

By default the script **stops before final submit** so you can review legal checkboxes. Set `AUTO_SUBMIT=true` in `.env` to auto-submit.

### Full pipeline

```bash
music-automation run --album-name "Midnight Groove Vol. 1" --tracks 8
music-automation run --album-name "My Album" --no-upload   # generate only
```

### Other commands

```bash
music-automation prompts --count 4          # preview Ollama prompts
music-automation prompts --count 1 --dry-run
music-automation credits                    # Suno credit balance
```

## Configuration

Edit [`config.yaml`](config.yaml):

```yaml
genres: [Funk, Soul, Disco, "R&B"]
genre_rotation: round_robin   # or random
album_genre: Funk             # DistroKid primary genre
seed_persona_genre: Soul
track_count: 8
vocalist_style: "consistent soulful male vocalist, warm tone, expressive phrasing"
```

## Output layout

```
output/albums/midnight-groove-vol-1/
  01 - Track Title.wav
  ...
  cover.jpg
  metadata.json
  manifest.json
state/persona.json
```

## Legal notice

You are responsible for DistroKid terms of service, store AI-disclosure requirements, and rights to distribute generated music. This tool automates workflows but does not replace human review before release.

## DistroKid selectors

DistroKid’s upload form changes over time. If automation fails, update selectors in [`src/distrokid_selectors.py`](src/distrokid_selectors.py) using browser DevTools. Debug screenshots are saved to `output/debug/` on failure.
