# External runtime dependencies

Original code is ISC; each external component remains subject to its own license. Setup retrieves dependencies from upstream rather than redistributing third-party binary archives.

- Python 3.12: https://www.python.org/psf/license/
- PySide6, shiboken6 and Qt components: https://doc.qt.io/qtforpython-6/licenses.html (LGPL/GPL/commercial, component-dependent). Review the upstream wheel notices.
- PyAV: https://github.com/PyAV-Org/PyAV (BSD-3-Clause; linked libraries have separate terms).
- cryptography: https://github.com/pyca/cryptography (Apache-2.0/BSD-3-Clause).
- cffi, pycparser: https://github.com/python-cffi/cffi and https://github.com/eliben/pycparser (MIT/BSD).
- yt-dlp 2026.11.23: https://github.com/yt-dlp/yt-dlp/releases/tag/2026.11.23 ; packaged Windows executable includes third-party components and is subject to its own distribution terms.
- mpv Windows build 20261105: https://github.com/shinchiro/mpv-winbuild-cmake/releases/tag/20261105 ; upstream source https://github.com/mpv-player/mpv and build recipes in the winbuild repository.
- FFmpeg / FFprobe: https://ffmpeg.org/download.html and https://ffmpeg.org/legal.html (build-dependent LGPL/GPL).
- Deno: https://deno.com/ and https://github.com/denoland/deno (MIT).

Windows system fonts are used if installed; no font files are redistributed. Original SFX included; commercial game audio and music excluded.
