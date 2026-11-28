# Local audio

The approved audio engine is included. The original interface sound bank is bundled. Optional local audio is loaded from the Windows user profile, not from GitHub.

To use a music file you have permission to use, create a folder named SOVEREIGN-PRIVATE-AUDIO under %LOCALAPPDATA%. In that folder create music.json with a JSON object containing a path field pointing to your own WAV, FLAC, OGG or MP3. Use escaped backslashes or forward slashes in JSON.

For custom stereo 48 kHz 16-bit PCM interface sounds, the engine checks a local bank in SOVEREIGN-PRIVATE-AUDIO/cp77-mainmenu-v221-clean. The manifest.json is an array of objects containing key, filename and sha256. Keys: hover, click, type, erase, enter, sweep, navigate, fetch, lock, launch, download. Each filename must match its key followed by a hyphen and end in .wav. At least one file per key is required. The engine checks SHA-256 before using the bank. Use only assets you are allowed to use.

No commercial game audio, local audio paths or personal settings are included.
