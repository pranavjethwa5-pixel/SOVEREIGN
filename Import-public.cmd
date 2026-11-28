@echo off
cd /d "%~dp0"
if not defined SOVEREIGN_YOUTUBE_API_KEY (
 echo Set SOVEREIGN_YOUTUBE_API_KEY in this local session first. Do not share the key.
 exit /b 2
)
"%~dp0.venv\Scripts\python.exe" "%~dp0public_ingest.py" api 500
exit /b %ERRORLEVEL%
