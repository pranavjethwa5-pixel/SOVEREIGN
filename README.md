# SOVEREIGN

A local video catalog, search engine and media client for Windows.

I built this because I wanted to find technical videos across different websites without depending on YouTube's recommendation system. The app keeps its own catalog, ranks videos on the PC and stores the personal library locally. It doesn't require a SOVEREIGN account or subscription.

## Features

- Search and filter videos by topic, subtopic and source across 125 technical disciplines.
- Local recommendations based on topic interest, channel interest and viewing history.
- Native video playback through mpv on supported sources; external playback where required.
- Download permitted videos to a chosen folder, with resolution and bandwidth controls.
- Local playlists, saved links, history and an encrypted personal library.
- Black-and-white interface with light/dark themes, resizable panels, animations and independent audio controls.

## Implementation

| Component | Implementation |
| --- | --- |
| Desktop UI | Python 3.12, PySide6 / Qt |
| Catalog and search | SQLite, FTS5, indexed queries and paginated results |
| Recommendation engine | C++ DLL called through ctypes |
| Media playback | mpv |
| Downloads | yt-dlp, FFmpeg, FFprobe |
| Library encryption | AES-256-GCM, HKDF-SHA256, Windows DPAPI |

### Ranking

The default technical feed ranks records by a base catalog score, topic and channel weights, and a penalty for previously opened videos. The C++ ranker sorts records within each discipline and interleaves the ranked groups to maintain topic diversity. SQLite queries materialize only the requested page.

See [sv_rank.cpp](sv_rank.cpp), [native_rank.py](native_rank.py) and [public_index.py](public_index.py).

### Download pipeline

For supported sources, the downloader resolves metadata, selects exact format IDs and checks the original audio track. The metadata is passed to yt-dlp through stdin to avoid a second extraction. Transfers use a separate staging directory so incomplete files can be retained for recovery.

FFmpeg merges video and audio by stream copy into Matroska where required. FFprobe checks the streams and duration, and SHA-256 is recorded for the finished file. Downloads are limited to permitted content and supported adapters; no DRM bypass or browser-cookie extraction.

See [original_audio.py](original_audio.py), [download_safe.py](download_safe.py) and [media.py](media.py).

### Local storage

The public catalog is SQLite. The personal library uses AES-256-GCM with a key derived using HKDF-SHA256 from a DPAPI-protected random root key. Library updates use atomic file replacement.

See [security.py](security.py). Encryption does not protect against a compromised Windows account or running process.

## Installation

Windows x64. Internet access is required for initial setup.

1. Download and extract the [v0.4.21 release](https://github.com/pranavjethwa5-pixel/SOVEREIGN/releases/tag/v0.4.21), or clone this repository.
2. Install [Python 3.12 x64](https://www.python.org/downloads/), [FFmpeg/FFprobe](https://ffmpeg.org/download.html) and [Deno](https://deno.com/). Add the tools to PATH.
3. Run Setup.cmd. It creates a virtual environment, installs the pinned Python packages, fetches yt-dlp and mpv with SHA-256 checks, restores the SQLite catalog and creates a desktop shortcut.
4. Open SOVEREIGN from the desktop or run Launch.cmd.

This is a source distribution, not a standalone offline installer. The release includes original interface sounds; no commercial soundtrack is bundled.

## Catalog

The expanded development catalog contains over 96,000 video references (96,115 at the latest local count). The GitHub release ships a smaller starter database of 34,878 records:

| Source | Records |
| --- | ---: |
| TIB AV-Portal | 32,579 |
| FOSDEM | 2,083 |
| Blender PeerTube | 208 |
| CCC | 8 |

The database contains metadata and links, not video files. The TIB records come from its November 23, 2026 open-data dump. The remaining development catalog includes YouTube, Internet Archive, Vimeo and other references. Bulk metadata pending redistribution review and private search records are excluded from the published database. Downloaded media and cached images are not bundled. Course records are not included.

See [DATA.md](DATA.md) and [catalog-manifest.json](data/catalog-manifest.json).

## Development

After setup, run:

    .venv\Scripts\python.exe sovereign.py

To check the installation:

    .venv\Scripts\python.exe smoke_test.py

The native C++ source and Windows x64 DLLs are included. Dependency versions are listed in [requirements-r05.3.lock](requirements-r05.3.lock).

Search, refresh and playback contact third-party services. Their availability, terms and restrictions still apply. The software has not undergone an independent security audit.

## License

[ISC](LICENSE) for original project code and assets. Dependencies and source metadata retain their respective licenses. See [THIRD_PARTY.md](THIRD_PARTY.md) and [SECURITY.md](SECURITY.md).
