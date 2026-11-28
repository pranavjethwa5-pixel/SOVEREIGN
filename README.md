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

1. Download and extract the [current source](https://github.com/pranavjethwa5-pixel/SOVEREIGN/tree/main), or clone this repository.
2. Run Setup.cmd. If needed it uses Windows Package Manager to install Python 3.12 x64, FFmpeg/FFprobe and Deno. It then installs the pinned Python packages, fetches yt-dlp and mpv with SHA-256 checks, restores the SQLite catalog and creates a desktop shortcut.
3. If Windows Package Manager is unavailable, install those three prerequisites from their upstream distributors and rerun Setup.cmd.
4. Open SOVEREIGN from the desktop or run Launch.cmd.

This is an online setup distribution, not a standalone offline installer. Upstream runtimes are installed rather than repackaged. The release includes original interface sounds; no commercial soundtrack is bundled. See [AUDIO.md](AUDIO.md) for local audio configuration.

## Catalog

95,769 public video references across 8 sources, 921 courses and 36,783 lesson positions.

| Source | Records |
| --- | ---: |
| YouTube | 60,114 |
| TIB | 32,579 |
| FOSDEM | 2,083 |
| Internet Archive | 721 |
| PeerTube | 208 |
| Vimeo | 55 |
| CCC | 8 |
| Independent | 1 |

The database stores public links, titles, local classifications and course relationships, not videos. 346 private search records from the development installation are omitted. Duration metadata is retained for all records that had it in the development catalog (95,052 records). 93,623 provider thumbnail references are included. Preview fetching is enabled by default; visible cards load and cache images locally. The existing 2.49 GB third-party image cache is not bundled. Descriptions are not shipped. Provider terms apply; redistribution permission for bulk platform metadata has not been independently established. See [DATA.md](DATA.md).

## Development

After setup, run:

    .venv\Scripts\python.exe sovereign.py

To check the installation:

    .venv\Scripts\python.exe smoke_test.py

The native C++ source and Windows x64 DLLs are included. Dependency versions are listed in [requirements-r05.3.lock](requirements-r05.3.lock).

Search, refresh and playback contact third-party services. Their availability, terms and restrictions still apply. The software has not undergone an independent security audit.

## License

[ISC](LICENSE) for original project code and assets. Dependencies and source metadata retain their respective licenses. See [THIRD_PARTY.md](THIRD_PARTY.md) and [SECURITY.md](SECURITY.md).
