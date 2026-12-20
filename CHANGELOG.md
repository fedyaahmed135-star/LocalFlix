# Changelog

## v1.5.0 — 2026-12-20

- Added a ready-to-run Docker image with the desktop and video dependencies included.
- Added a launcher that downloads the published image or builds it from source.
- Added desktop shortcut installation for Docker mode and a multi-architecture GitHub Actions publishing workflow.

## v1.4.2 — 2026-12-20

- Excluded MP4 assets stored inside game mods and common application directories.
- Kept ordinary MP4 files in user folders and mounted drives visible.
- Started a fresh index cache for the new path filters.

## v1.4.1 — 2026-12-20

- Limited the library to MP4 files.
- Added a new MP4-only index cache so older video formats do not appear from previous scans.

## v1.4.0 — 2026-12-19

- Added a Rust indexer that searches accessible mounted drives for video files.
- Moved full-drive scans to a background task and added an incremental disk cache.
- Removed manual folder and OBS entries from Settings. The library discovers videos automatically.
- Kept video thumbnails loading in the background as cards become visible.

## v1.3.1 — 2026-12-19

- Moved the language selector into Settings.
- Removed emoji markers from the folder list in Settings.

## v1.3.0 — 2026-12-19

- Combined the Home and Library sections into one Library page.
- Kept card and list views, search, and YouTube downloads together in the library.

## v1.2.0 — 2026-12-19

- Added English and Azerbaijani interface languages.
- Saved the selected language in the user's settings.

## v1.1.0 — 2026-12-12

- Simplified the main window with a neutral dark theme and clearer control labels.
- Added automatic OBS recording-folder detection and scanning.
- Updated the player controls and README.

## v1.0.0 — 2026-12-05

- First desktop release with local video search, list and card views, playback, and YouTube downloads.

## Versioning

Use Git tags in the `vMAJOR.MINOR.PATCH` format for releases. Add a short entry here for each release, then commit and tag that release.
