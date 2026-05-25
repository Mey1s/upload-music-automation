"""DistroKid upload form selectors — update when DistroKid changes their UI."""

# Login
LOGIN_URL = "https://distrokid.com/signin/"
UPLOAD_URL = "https://distrokid.com/new/"

# Common patterns (may need adjustment per account state)
SELECTORS = {
    "upload_music_link": 'a:has-text("Upload")',
    "album_option": 'text=album',
    "album_option_alt": '[data-testid="album"], label:has-text("Album")',
    "album_title": 'input[name*="album"], input[placeholder*="album" i]',
    "artist_name": 'input[name*="artist"], input[placeholder*="artist" i]',
    "genre_select": 'select[name*="genre"], [aria-label*="genre" i]',
    "release_date": 'input[type="date"]',
    "cover_upload": 'input[type="file"][accept*="image"]',
    "track_title": 'input[name*="title"], input[placeholder*="song" i]',
    "track_audio": 'input[type="file"][accept*="audio"], input[type="file"][accept*="wav"]',
    "add_track": 'button:has-text("Add"), a:has-text("Add track")',
    "songwriter": 'input[name*="writer"], input[placeholder*="writer" i]',
    "composer": 'input[name*="composer"]',
    "submit": 'button:has-text("Submit"), button:has-text("Upload")',
    "done": 'text=done',
}

# Timeouts (ms)
NAV_TIMEOUT = 60_000
ACTION_TIMEOUT = 30_000
